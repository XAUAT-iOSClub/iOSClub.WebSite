using System.Net;
using System.Text.Json;
using iOSClub.Data;
using iOSClub.DataApi.Services;
using iOSClub.WebAPI.Common.Config;
using iOSClub.WebAPI.Services;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using StackExchange.Redis;

namespace iOSClub.Tests.IntegrationTests;

/// <summary>
/// 备份接口：完整备份只允许创始人和社长下载，部长只能查看状态。
/// </summary>
public class AdminBackupsTests : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly Mock<IBackupMetadataService> _backups = new();
    private readonly HttpClient _client;

    public AdminBackupsTests(WebApplicationFactory<Program> factory)
    {
        var options = new DbContextOptionsBuilder<ClubContext>()
            .UseInMemoryDatabase($"AdminBackups-{Guid.NewGuid()}")
            .Options;
        var redis = new Mock<IConnectionMultiplexer>();
        redis.Setup(r => r.GetDatabase(It.IsAny<int>(), It.IsAny<object>())).Returns(Mock.Of<IDatabase>());

        _backups.SetupGet(b => b.IsConfigured).Returns(true);
        _backups.Setup(b => b.CreateDownloadUrlAsync(It.IsAny<BackupManifest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync("https://example.com/backup");
        SetManifest(DateTimeOffset.UtcNow);

        _client = factory.WithWebHostBuilder(builder => builder.UseEnvironment("Testing").ConfigureServices(services =>
        {
            services.Remove(services.Single(d => d.ServiceType == typeof(IDbContextFactory<ClubContext>)));
            services.AddSingleton<IDbContextFactory<ClubContext>>(new TestDbContextFactory(options));
            services.AddSingleton(redis.Object);
            services.AddSingleton(Mock.Of<IEmailService>());
            services.AddSingleton(_backups.Object);
            services.AddAuthentication(authentication =>
            {
                authentication.DefaultAuthenticateScheme = TestAuthHandler.SchemeName;
                authentication.DefaultChallengeScheme = TestAuthHandler.SchemeName;
            }).AddScheme<AuthenticationSchemeOptions, TestAuthHandler>(TestAuthHandler.SchemeName, _ => { });
        })).CreateClient();
    }

    private void SetManifest(DateTimeOffset createdAt) =>
        _backups.Setup(b => b.GetLatestManifestAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new BackupManifest
            {
                Status = "success", CreatedAt = createdAt, ObjectKey = "backups/db/a.dump", FileName = "a.dump"
            });

    private Task<HttpResponseMessage> GetAsync(string path, string? role)
    {
        var request = new HttpRequestMessage(HttpMethod.Get, path);
        if (role is null) request.Headers.Add("X-Test-Anonymous", "true");
        else request.Headers.Add("X-Test-Identity", role);
        return _client.SendAsync(request);
    }

    [Theory]
    [InlineData("Founder", HttpStatusCode.OK, HttpStatusCode.OK)]
    [InlineData("President", HttpStatusCode.OK, HttpStatusCode.OK)]
    [InlineData("Minister", HttpStatusCode.OK, HttpStatusCode.Forbidden)]
    [InlineData("Department", HttpStatusCode.Forbidden, HttpStatusCode.Forbidden)]
    [InlineData("Member", HttpStatusCode.Forbidden, HttpStatusCode.Forbidden)]
    [InlineData(null, HttpStatusCode.Unauthorized, HttpStatusCode.Unauthorized)]
    public async Task Access_IsLimitedByRole(string? role, HttpStatusCode status, HttpStatusCode download)
    {
        Assert.Equal(status, (await GetAsync("/AdminBackups/status", role)).StatusCode);
        Assert.Equal(download, (await GetAsync("/AdminBackups/latest/download-url", role)).StatusCode);
    }

    [Theory]
    [InlineData(35, false)]
    [InlineData(37, true)]
    public async Task Status_FlagsInterruptedBackups(int ageHours, bool expected)
    {
        SetManifest(DateTimeOffset.UtcNow.AddHours(-ageHours));

        var response = await GetAsync("/AdminBackups/status", "Minister");

        using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        Assert.Equal(expected, json.RootElement.GetProperty("data").GetProperty("isStale").GetBoolean());
    }

    [Fact]
    public async Task DownloadUrl_UsesVirtualHostedAddressAndRejectsForeignKeys()
    {
        var options = BackupStorageOptions.FromConfiguration(new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["BACKUP_S3_ENDPOINT"] = "https://cos.ap-guangzhou.myqcloud.com",
                ["BACKUP_S3_REGION"] = "ap-guangzhou",
                ["BACKUP_S3_BUCKET"] = "iosclub-backup-1250000000",
                ["BACKUP_S3_ACCESS_KEY_ID"] = "id",
                ["BACKUP_S3_SECRET_ACCESS_KEY"] = "secret"
            }).Build());
        var service = new BackupMetadataService(options, NullLogger<BackupMetadataService>.Instance);

        var url = new Uri(await service.CreateDownloadUrlAsync(new BackupManifest { ObjectKey = "backups/db/a.dump" }));

        // COS 新建的存储桶会拒绝 path-style 地址。
        Assert.Equal("iosclub-backup-1250000000.cos.ap-guangzhou.myqcloud.com", url.Host);
        Assert.Equal("/backups/db/a.dump", url.AbsolutePath);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.CreateDownloadUrlAsync(new BackupManifest { ObjectKey = "other/a.dump" }));
    }
}
