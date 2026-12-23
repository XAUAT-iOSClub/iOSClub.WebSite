using System.Security.Claims;
using System.Text;
using System.Text.Json;
using iOSClub.Data.DataObjects;
using iOSClub.DataApi.Repositories;
using iOSClub.DataApi.Services;
using iOSClub.WebAPI.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.WebUtilities;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using StackExchange.Redis;

namespace iOSClub.Tests.ServiceTests;

/// <summary>
/// SSO 回调只认 store-session 签发的一次性票据，跳转目标只取服务端存下的授权参数。
/// </summary>
public class SsoTicketTests
{
    private const string UserId = "2024000001";
    private const string ClientId = "demo";
    private const string RedirectUri = "https://app.example/cb";

    private readonly Dictionary<string, RedisValue> _cache = [];
    private readonly ClientApplicationDO _client = new()
    {
        ClientId = ClientId, RedirectUris = RedirectUri, IsActive = true
    };
    private readonly SSOController _controller;

    public SsoTicketTests()
    {
        var database = new Mock<IDatabase>();
        database.Setup(d => d.StringGetAsync(It.IsAny<RedisKey>(), It.IsAny<CommandFlags>()))
            .ReturnsAsync((RedisKey key, CommandFlags _) => _cache.GetValueOrDefault(key.ToString(), RedisValue.Null));
        database.Setup(d => d.KeyDeleteAsync(It.IsAny<RedisKey>(), It.IsAny<CommandFlags>()))
            .ReturnsAsync((RedisKey key, CommandFlags _) => _cache.Remove(key.ToString()));
        database.Setup(d => d.StringSetAsync(It.IsAny<RedisKey>(), It.IsAny<RedisValue>(),
                It.IsAny<Expiration>(), It.IsAny<ValueCondition>(), It.IsAny<CommandFlags>()))
            .Callback((RedisKey key, RedisValue value, Expiration _, ValueCondition _, CommandFlags _) =>
                _cache[key.ToString()] = value)
            .ReturnsAsync(true);

        var redis = new Mock<IConnectionMultiplexer>();
        redis.Setup(r => r.GetDatabase(It.IsAny<int>(), It.IsAny<object>())).Returns(database.Object);

        var clients = new Mock<IClientApplicationRepository>();
        clients.Setup(c => c.GetByClientIdAsync(ClientId)).ReturnsAsync(_client);

        _controller = new SSOController(
            Mock.Of<ILoginService>(),
            Mock.Of<IStudentRepository>(),
            Mock.Of<IStaffRepository>(),
            clients.Object,
            redis.Object,
            new ConfigurationBuilder().Build(),
            NullLogger<SSOController>.Instance,
            null!)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity(
                    [
                        new Claim(ClaimTypes.NameIdentifier, UserId),
                        new Claim(ClaimTypes.Role, "Member")
                    ], "JWT"))
                }
            }
        };
    }

    private static string Encode(SSOController.AuthState state) =>
        Convert.ToBase64String(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(state)));

    /// <summary>走一次真实的 authorize，返回登录页拿到的 state。</summary>
    private async Task<string> AuthorizeAsync(string state = "state-1")
    {
        var redirect = Assert.IsType<RedirectResult>(await _controller.Authorize(ClientId, RedirectUri, state));
        return QueryHelpers.ParseQuery(new Uri(redirect.Url).Query)["state"].ToString();
    }

    private Task<IActionResult> StoreAsync(string state, string clientId = ClientId) =>
        _controller.StoreSession(new SSOController.StoreSessionRequest { State = state, ClientId = clientId });

    private async Task<string> GetTicketAsync(string state)
    {
        var ok = Assert.IsType<OkObjectResult>(await StoreAsync(state));
        using var document = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        return document.RootElement.GetProperty("ticket").GetString()!;
    }

    [Fact]
    public async Task Callback_ValidTicket_RedirectsWithCodeBoundToTheUser()
    {
        var ticket = await GetTicketAsync(await AuthorizeAsync());

        var redirect = Assert.IsType<RedirectResult>(await _controller.Callback(ticket));

        Assert.StartsWith(RedirectUri + "?", redirect.Url);
        var query = QueryHelpers.ParseQuery(new Uri(redirect.Url).Query);
        Assert.Equal("state-1", query["state"].ToString());
        var code = JsonSerializer.Deserialize<SSOController.AuthCodeInfo>(
            _cache[$"oauth:code:{query["code"]}"].ToString());
        Assert.Equal(UserId, code!.UserId);
        Assert.Equal(ClientId, code.ClientId);
    }

    [Fact]
    public async Task Callback_TicketCannotBeReused()
    {
        var ticket = await GetTicketAsync(await AuthorizeAsync());

        Assert.IsType<RedirectResult>(await _controller.Callback(ticket));
        Assert.IsType<BadRequestObjectResult>(await _controller.Callback(ticket));
    }

    [Fact]
    public async Task Callback_StateIsNotAcceptedInPlaceOfTicket()
    {
        // 发起授权的人知道 state，但拿不到受害者浏览器收到的票据。
        var state = await AuthorizeAsync();
        var ticket = await GetTicketAsync(state);

        Assert.IsType<BadRequestObjectResult>(await _controller.Callback(state));
        Assert.IsType<BadRequestObjectResult>(await _controller.Callback("state-1"));
        Assert.IsType<BadRequestObjectResult>(await _controller.Callback(null));
        Assert.IsType<RedirectResult>(await _controller.Callback(ticket));
    }

    [Fact]
    public async Task StoreSession_ForgedStateWithoutAuthorize_IsRejected()
    {
        var forged = Encode(new SSOController.AuthState
        {
            State = "forged", ClientId = ClientId, RedirectUri = "https://evil.example", ResponseType = "token"
        });

        Assert.IsType<BadRequestObjectResult>(await StoreAsync(forged));
        Assert.Empty(_cache);
    }

    [Fact]
    public async Task Callback_TamperedRedirectUri_IsIgnored()
    {
        await AuthorizeAsync();
        var tampered = Encode(new SSOController.AuthState
        {
            State = "state-1", ClientId = ClientId, RedirectUri = "https://evil.example", ResponseType = "token"
        });

        var redirect = Assert.IsType<RedirectResult>(
            await _controller.Callback(await GetTicketAsync(tampered)));

        Assert.StartsWith(RedirectUri + "?code=", redirect.Url);
    }

    [Fact]
    public async Task StoreSession_ClientDiffersFromAuthorize_IsRejected()
    {
        Assert.IsType<BadRequestObjectResult>(await StoreAsync(await AuthorizeAsync(), "other"));
    }

    [Fact]
    public async Task StoreSession_MalformedState_IsRejected()
    {
        Assert.IsType<BadRequestObjectResult>(await StoreAsync("not base64!"));
    }

    [Fact]
    public async Task Callback_RedirectUriRemovedFromWhitelist_IsRejected()
    {
        var ticket = await GetTicketAsync(await AuthorizeAsync());
        _client.RedirectUris = "https://app.example/other";

        Assert.IsType<BadRequestObjectResult>(await _controller.Callback(ticket));
    }

    [Theory]
    [InlineData("token")]
    [InlineData("id_token")]
    [InlineData("id_token token")]
    public async Task Authorize_ImplicitFlow_IsRejected(string responseType)
    {
        Assert.IsType<BadRequestObjectResult>(
            await _controller.Authorize(ClientId, RedirectUri, "state-1", responseType));
        Assert.Empty(_cache);
    }
}
