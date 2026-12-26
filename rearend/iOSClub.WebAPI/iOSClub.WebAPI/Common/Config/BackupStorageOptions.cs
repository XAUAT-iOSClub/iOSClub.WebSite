namespace iOSClub.WebAPI.Common.Config;

/// <summary>
/// 备份存储（腾讯云 COS 或其他 S3 兼容服务）的只读配置。
/// 只用于读取 latest.json 并生成单个对象的短时下载链接；写入由 iosclub-backup 容器完成。
/// </summary>
public sealed class BackupStorageOptions
{
    /// <summary>
    /// 不含桶名的 API 地址，形如 https://cos.ap-guangzhou.myqcloud.com
    /// </summary>
    public string Endpoint { get; init; } = "";

    public string Region { get; init; } = "";

    /// <summary>
    /// 私有备份桶名称，COS 需带 APPID，形如 iosclub-backup-1250000000
    /// </summary>
    public string Bucket { get; init; } = "";

    /// <summary>
    /// 备份对象前缀，用于定位 latest.json 并校验其中的 objectKey 不会越界。
    /// </summary>
    public string Prefix { get; init; } = "backups/";

    public string ManifestKey => Prefix + "latest.json";

    /// <summary>
    /// 将桶名放在 URL 路径中。COS 使用 false，MinIO 等通常为 true。
    /// </summary>
    public bool ForcePathStyle { get; init; }

    public string AccessKeyId { get; init; } = "";

    public string SecretAccessKey { get; init; } = "";

    /// <summary>
    /// 预签名下载链接有效期（分钟）。
    /// </summary>
    public int DownloadUrlExpiryMinutes { get; init; } = 5;

    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(Endpoint) &&
        !string.IsNullOrWhiteSpace(Region) &&
        !string.IsNullOrWhiteSpace(Bucket) &&
        !string.IsNullOrWhiteSpace(AccessKeyId) &&
        !string.IsNullOrWhiteSpace(SecretAccessKey);

    public static BackupStorageOptions FromConfiguration(IConfiguration configuration)
    {
        string Get(string key, string fallback = "")
        {
            var value = configuration[key];
            return string.IsNullOrWhiteSpace(value) ? fallback : value.Trim();
        }

        var prefix = Get("BACKUP_S3_PREFIX", "backups").Trim('/');

        return new BackupStorageOptions
        {
            Endpoint = Get("BACKUP_S3_ENDPOINT"),
            Region = Get("BACKUP_S3_REGION"),
            Bucket = Get("BACKUP_S3_BUCKET"),
            Prefix = prefix.Length == 0 ? "" : prefix + "/",
            ForcePathStyle = Get("BACKUP_S3_FORCE_PATH_STYLE").Equals("true", StringComparison.OrdinalIgnoreCase),
            AccessKeyId = Get("BACKUP_S3_ACCESS_KEY_ID"),
            SecretAccessKey = Get("BACKUP_S3_SECRET_ACCESS_KEY"),
            DownloadUrlExpiryMinutes = int.TryParse(Get("BACKUP_DOWNLOAD_URL_EXPIRY_MINUTES"), out var minutes)
                ? Math.Clamp(minutes, 1, 60)
                : 5
        };
    }
}
