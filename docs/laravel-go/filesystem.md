# 文件存储

- [简介](#introduction)
- [配置](#configuration)
    - [公共盘](#the-public-disk)
    - [Laravel Cloud对象存储](#laravel-cloud-object-storage)
    - [S3 兼容磁盘](#s3-compatible-disks)
        - [超时](#s3-timeouts)
        - [加密与存储类别](#s3-encryption-and-storage-class)
        - [AWS 凭证](#aws-credentials)
    - [通读磁盘](#read-through-disks)
- [获取磁盘实例](#obtaining-disk-instances)
    - [按需磁盘](#on-demand-disks)
- [检索文件](#retrieving-files)
    - [下载文件](#downloading-files)
    - [文件网址](#file-urls)
    - [临时网址](#temporary-urls)
    - [文件路径](#file-paths)
    - [文件元数据](#file-metadata)
- [存储文件](#storing-files)
    - [流式传输大文件](#streaming-large-files)
    - [复制和移动文件](#copying-and-moving-files)
    - [文件上传](#file-uploads)
- [删除文件](#deleting-files)
- [目录](#directories)
- [测试](#testing)

<a name="introduction"></a>
## 简介

应用程序存储各种类型的文件，例如用户上传的头像、您生成的发票以及导出的夜间报告。 `storage`包为您提供了一个用于服务器磁盘上、[Laravel Cloud对象存储](#laravel-cloud-object-storage)中以及与 S3 兼容的对象存储中的文件的 API，因此无论文件位于您的服务器上还是在云中，读取和写入文件的代码都保持不变。

<a name="configuration"></a>
## 配置

文件位于指定磁盘上，每个磁盘要么是服务器上的目录，要么是 S3 兼容存储中的存储桶。 `FILESYSTEM_DISK`环境变量命名默认磁盘，供`storage`包的函数使用。 Laravel 为您定义了三个磁盘：

| 磁盘 | 地点 | 访问 |
| --- | --- | --- |
| `local` | `storage/app/private`（默认磁盘）。 | 你的处理者和[临时网址](#temporary-urls)。 |
| `public` | `storage/app/public`. | 任何人，来自`/storage`。 |
| `s3` | 设置`AWS_BUCKET`后，`AWS_*`变量配置的桶。 | 无论您的存储桶策略允许谁。 |

大多数应用只需要这些磁盘。要添加另一个磁盘（例如文档目录），请将其添加到应用选项的[`configure`功能](configuration.md#changing-laravels-configuration)中的`cfg.Filesystems.Disks`，该选项 Laravel 为你的应用及其测试运行。本地磁盘的根目录是相对于你的应用的[基本路径](configuration.md#the-base-path)：

```go
// bootstrap/app.go
package bootstrap

import (
	laravel "go.laravel.com"
	"go.laravel.com/config"
)

func Options() laravel.Options {
	return laravel.Options{
		Configure: configure,
		// ...
	}
}

func configure(cfg *config.Config, env *config.Env) {
	cfg.Filesystems.Disks["documents"] = config.LocalDisk{Root: "storage/app/documents"}
}
```

<a name="the-public-disk"></a>
### 公共盘

`public`盘存储任何人都可以下载的文件，例如用户头像。 Laravel 在`/storage`处提供其文件，因此存储在`avatars/1.png`处的文件将在`https://example.com/storage/avatars/1.png`处提供。

您添加的本地磁盘不会通过 HTTP 提供服务，除非您为其指定`Mount`（提供磁盘文件服务的 URL 路径）。仅挂载时，磁盘的文件只能通过[临时网址](#temporary-urls)下载。设置`Public`让任何人都可以直接下载：

```go
cfg.Filesystems.Disks["images"] = config.LocalDisk{
	Root:   "storage/app/images",
	Mount:  "/images",
	Public: true,
}

cfg.Filesystems.Disks["documents"] = config.LocalDisk{
	Root:  "storage/app/documents",
	Mount: "/documents",
}
```

通过此配置，任何人都可以从`https://example.com/images/banners/hero.png`下载`images`盘`banners/hero.png`处的文件，而只能通过临时 URL 从`/documents`下载`documents`盘上的文件。

如果应用程序的路由之一与磁盘的挂载路径匹配，则您的路由优先。

<a name="laravel-cloud-object-storage"></a>
### Laravel Cloud对象存储

当您部署到[Laravel Cloud](https://laravel.com/cloud)时，请将上传和生成的文件保留在[Laravel Cloud对象存储](https://laravel.com/cloud/docs/resources/object-storage)个存储桶中，而不是服务器的磁盘上，因为每次部署都从一个新磁盘开始，并且您的实例不共享一个磁盘。 Laravel Cloud对象存储开箱即用，无需安装 AWS SDK。

当你将存储桶附加到 Laravel Cloud 控制台中的环境时，Laravel 会在你选择的磁盘名称下为该存储桶添加一个磁盘。该磁盘会替换任何同名的内置磁盘（例如`local`或`public`），因此你的应用可以在开发中使用本地磁盘，在生产中使用云存储桶，而无需更改代码。如果你在控制台中将某个存储桶标记为环境的默认磁盘，则`storage`包的功能将使用该存储桶。

存储桶的可见性适用于其所有文件。公共存储桶中的文件在存储桶的公共域上有[公共网址](#file-urls)，而私有存储桶中的文件只能通过[临时网址](#temporary-urls)下载，最长持续7天。如果您的应用程序同时存储公共文件和私有文件，请附加一个私有存储桶作为默认磁盘，并附加一个名为`public`的公共存储桶。

要从外部 Laravel Cloud 访问 Laravel Cloud 存储桶（例如，在本地开发期间），请在`configure`函数中添加`config.CloudDisk`，并使用控制台中的存储桶名称、端点和访问密钥。对于私人存储桶，省略`URL`：

```go
cfg.Filesystems.Disks["avatars"] = config.CloudDisk{
	Bucket:   "avatars",
	Endpoint: env.String("CLOUD_BUCKET_ENDPOINT"),
	URL:      "https://avatars.laravel.cloud",
	Credentials: config.AWSCredentials{
		AccessKeyID:     env.String("CLOUD_BUCKET_KEY"),
		SecretAccessKey: env.String("CLOUD_BUCKET_SECRET"),
	},
}
```

<a name="s3-compatible-disks"></a>
### S3 兼容磁盘

要将文件存储在 Amazon S3 或其他与 S3 兼容的对象存储中，请在`.env`文件中设置`AWS_*`变量。设置`AWS_BUCKET`添加`s3`磁盘，Laravel 将其请求签名到 S3 本身，因此不需要安装 AWS SDK。如果你省略访问密钥和密钥，Laravel 会按照 AWS 命令行工具的方式查找[凭证](#aws-credentials)，包括从 EC2 或 ECS IAM 角色：

```ini
FILESYSTEM_DISK=s3

AWS_ACCESS_KEY_ID=your-key
AWS_SECRET_ACCESS_KEY=your-secret
AWS_DEFAULT_REGION=us-east-1
AWS_BUCKET=your-bucket
```

`s3`磁盘可与任何 S3 兼容的服务配合使用，包括 Cloudflare R2、DigitalOcean Spaces 和 MinIO。将`AWS_ENDPOINT`设置为您的提供商的端点，并为需要路径样式 URL 的提供商（例如 MinIO）启用`AWS_USE_PATH_STYLE_ENDPOINT`。对于 Cloudflare R2，同样将`AWS_DEFAULT_REGION`设置为`auto`：

```ini
AWS_ENDPOINT=https://objects.example.com
AWS_USE_PATH_STYLE_ENDPOINT=true
AWS_URL=https://cdn.example.com
```

`AWS_URL`设置磁盘[公共文件 URL](#file-urls)的起始位置，比如你的CDN域名。您的存储桶的策略控制其文件是否可公开读取。 Laravel 永远不会更改文件的权限，因此私有存储桶中文件的公共 URL 不会公开该文件。

要配置另一个S3存储桶，请在`configure`函数中添加`config.S3Disk`。您还可以设置`Credentials`、`Endpoint`、`PathStyle`、`URL`来自定义磁盘：

```go
cfg.Filesystems.Disks["documents"] = config.S3Disk{
	Bucket:    "acme-documents",
	Region:    "eu-west-1",
	Endpoint:  "https://objects.example.com",
	PathStyle: true,
	URL:       "https://documents.example.com",
	Credentials: config.AWSCredentials{
		AccessKeyID:     env.String("DOCS_AWS_ACCESS_KEY_ID"),
		SecretAccessKey: env.String("DOCS_AWS_SECRET_ACCESS_KEY"),
	},
}
```

<a name="s3-timeouts"></a>
#### 超时

默认情况下，S3 磁盘最多等待 30 秒才能打开 TCP 连接，并且没有请求超时。要更改这些限制，请在`config.S3Disk`上设置`ConnectTimeout`和`Timeout`：

```go
cfg.Filesystems.Disks["documents"] = config.S3Disk{
	Bucket:         "acme-documents",
	Region:         "eu-west-1",
	ConnectTimeout: 5 * time.Second,
	Timeout:        30 * time.Second,
}
```

`Timeout`适用于每个请求，包括发送文件所花费的时间。对于分段上传，每个部分都有自己的超时时间。对于下载，超时会在 S3 返回响应消息头时结束，因此你可能需要更长的时间来读取文件。

<a name="s3-encryption-and-storage-class"></a>
#### 加密与存储类别

如果你的存储桶的策略拒绝不请求服务器端加密的上传，则默认 S3 磁盘的每次写入都会失败并显示`AccessDenied`。要请求对磁盘存储的每个文件进行加密，请在`config.S3Disk`上设置`ServerSideEncryption`。你还可以选择用于加密文件的 KMS 密钥，并为你很少阅读的文件选择更便宜的存储类别：

```go
cfg.Filesystems.Disks["uploads"] = config.S3Disk{
	Bucket:               "acme-uploads",
	Region:               "eu-west-1",
	ServerSideEncryption: "aws:kms",
	KMSKeyID:             "alias/uploads",
	BucketKeyEnabled:     true,
	StorageClass:         "STANDARD_IA",
}
```

如果你希望使用 S3 管理的密钥，请将`ServerSideEncryption`设置为`AES256`并省略`KMSKeyID`和`BucketKeyEnabled`。`BucketKeyEnabled`开启 S3 Bucket Key，通过减少对 KMS 的请求来降低你的 KMS 成本。

<a name="aws-credentials"></a>
#### AWS 凭证

在 AWS 上，您通常会给服务器一个 IAM 角色，而不是将长期密钥复制到`.env`中。当磁盘没有密钥时，Laravel 会在`AWS_*`环境变量中查找凭证，然后在`AWS_PROFILE`命名的配置文件中查找，然后在 EC2、ECS 或 EKS 为服务器提供的角色中查找，并在角色的临时凭证过期之前刷新它们。如果没有`AWS_DEFAULT_REGION`，Laravel 会在相同位置查找区域，并在没有设置 1 的情况下使用`us-east-1`。

在您自己的机器上，您可以设置`AWS_PROFILE`作为您已在AWS命令行工具中使用的配置文件，包括您使用`aws sso login`登录的配置文件：

```ini
AWS_PROFILE=acme-staging
AWS_BUCKET=acme-staging-uploads
```

<a name="read-through-disks"></a>
### 通读磁盘

当您将文件从一个磁盘移动到另一个磁盘（例如从本地存储移动到 S3）时，直读磁盘可让您的应用程序在移动过程中保持在线状态。读取首先检查主磁盘，当主磁盘没有文件时回退到辅助磁盘，而写入始终转到主磁盘：

```go
cfg.Filesystems.Disks["uploads"] = config.ReadThroughDisk{Primary: "s3", Fallback: "local"}
```

默认情况下，当读取在后备磁盘上找到文件时，Laravel 会将该文件复制到主磁盘，以便将来的读取在那里找到它。如果该复制失败，Laravel 会记录失败并且读取仍然成功，除非您将`Promotion`设置为`config.PromoteRequired`。要将文件保留在后备磁盘上，请将`Promotion`设置为`config.PromoteNever`。

删除文件会将其从两个磁盘中删除，因此过时的副本无法从回退中重新出现。

<a name="obtaining-disk-instances"></a>
## 获取磁盘实例

`storage`包的功能可以在您的默认磁盘上运行。每个都首先获取一个上下文，然后在处理函数中传递请求。例如，此处理函数将 CSV 报告写入默认磁盘：

```go
package reports

import (
	"go.laravel.com/storage"
	"go.laravel.com/web"
)

func Store(r *web.Request) *web.Response {
	err := storage.Put(r, "reports/monthly.csv", []byte("name,total\nTaylor,42\n"))
	if err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

要定位特定磁盘，请将其名称传递给`storage.Use`，这将返回一个磁盘，其中包含每个包功能的方法。当您的配置没有具有该名称的磁盘时，调用会出现混乱：

```go
err := storage.Use("s3").Put(r, "reports/monthly.csv", []byte("name,total\nTaylor,42\n"))
```

存储函数可以在应用程序运行的任何地方工作，包括处理函数、[控制台命令](console.md)和[队列任务](queues.md)。在处理函数外，传递您收到的`ctx`。路径是相对于磁盘根目录的，所以`local`磁盘上的`reports/monthly.csv`映射到`storage/app/private/reports/monthly.csv`。以`/`开头或包含`..`段的路径失败，并出现与`fs.ErrInvalid`匹配的错误。

有一些函数采用磁盘而不是磁盘名称，例如`web.DiskDownload`。为默认磁盘输入`storage.From(r)`，为命名磁盘输入`storage.Use("public")`。

<a name="on-demand-disks"></a>
### 按需磁盘

当你需要配置中未定义的磁盘时（例如，传递给控制台命令的目录），请使用`storage.Build`构建一个：

```go
import (
	"go.laravel.com/config"
	"go.laravel.com/storage"
)

imports, err := storage.Build(ctx, config.LocalDisk{Root: "/var/imports"})
if err != nil {
	return err
}

orders, err := imports.Get(ctx, "orders.csv")
```

Laravel 不提供内置的本地磁盘，因此它没有挂载并且无法生成 URL，尽管它仍然可以发送[下载](#downloading-files)。内置的 S3 或 Laravel Cloud磁盘照常生成公共 URL 和临时 URL。

<a name="retrieving-files"></a>
## 检索文件

使用`storage.Get`读取文件的字节，或使用`storage.JSON`将 JSON 文件解码为你在括号中命名的类型，例如设置结构：

```go
import "go.laravel.com/storage"

type Settings struct {
	Theme         string `json:"theme"`
	Notifications bool   `json:"notifications"`
}

contents, err := storage.Get(r, "reports/monthly.csv")

settings, err := storage.JSON[Settings](r, "settings.json")
```

由于`Get`和`JSON`将整个文件读取到内存中，因此它们拒绝大于 8 MiB 的文件，并出现与`storage.ErrTooLarge`匹配的错误。对于较大的文件，可以用`GetWithLimit`提高限制，或者用`ReadStream`打开文件并边读边读。 `ReadStream`返回的`*storage.File`是`io.ReadSeekCloser`，因此您可以将其传递给任何读取`io.Reader`的内容，例如`csv.NewReader`。完成后关闭文件：

```go
contents, err := storage.GetWithLimit(ctx, "exports/orders.csv", 32<<20)

file, err := storage.ReadStream(ctx, "exports/orders.csv")
if err != nil {
	return err
}
defer file.Close()

orders := csv.NewReader(file)

// Read each order...
```

检查是否存在`storage.Exists`或`storage.Missing`的文件：

```go
exists, err := storage.Exists(r, "reports/monthly.csv")
```

读取丢失的文件失败，并出现与`fs.ErrNotExist`匹配的错误。使用`web.Fail`从处理函数返回该错误会产生`500`响应，因为丢失的内部文件通常意味着存在错误。当请求命名文件时，用`404`代替回答：

```go
package reports

import (
	"errors"
	"io/fs"
	"net/http"

	"go.laravel.com/storage"
	"go.laravel.com/web"
)

func Show(r *web.Request) *web.Response {
	contents, err := storage.Get(r, "reports/"+r.PathValue("name"))
	if errors.Is(err, fs.ErrNotExist) {
		return web.Abort(http.StatusNotFound)
	}
	if err != nil {
		return web.Fail(err)
	}

	return web.Text(string(contents))
}
```

<a name="downloading-files"></a>
### 下载文件

从处理函数返回`web.DiskDownload`以提示浏览器保存文件。浏览器会以你输入的名称保存文件，或者在你输入`""`时以路径的文件名保存文件。要在浏览器中显示文件（例如 PDF 或图像），请返回`web.DiskFile`。当文件不存在时，两者都会回答`404`：

```go
package invoices

import (
	"go.laravel.com/storage"
	"go.laravel.com/web"
)

func Download(r *web.Request) *web.Response {
	// Verify that the user is authorized to view this invoice...

	path := "invoices/" + r.PathValue("invoice") + ".pdf"

	return web.DiskDownload(storage.From(r), path, "Invoice.pdf")
}
```

由于下载会通过您的处理函数，因此您可以授权每个请求。对发票等私人文件使用`web.DiskDownload`，而不是公开公共 URL。

<a name="file-urls"></a>
### 文件网址

调用`URL`获取`public`磁盘、设置`Public`的本地磁盘、公共 Laravel Cloud 存储桶或 S3 磁盘上文件的公共 URL：

```go
link, err := storage.Use("public").URL(r, "avatars/1.png")
```

在`public`盘上，返回`https://example.com/storage/avatars/1.png`。在公共 Laravel Cloud 存储桶上，它返回存储桶公共域上的 URL。在 S3 磁盘上，如果您设置了它，则使用`AWS_URL`，否则使用存储桶自己的 URL。

<a name="temporary-urls"></a>
### 临时网址

要授予对私有文件的限时访问权限，请生成签名的临时 URL：

```go
link, err := storage.TemporaryURL(r, "invoices/1.pdf", 5*time.Minute)
```

在本地磁盘上，Laravel 使用您的应用程序密钥对 URL 进行签名，并从磁盘的[安装](#the-public-disk)处提供文件。在 S3 和 Laravel Cloud 上，签名的 URL 会将浏览器直接发送到您的存储桶。

要提示浏览器下载文件而不是显示文件，请将`storage.DownloadAs`传递给`TemporaryURL`。你还可以通过`storage.ContentType`设置文件的 MIME 类型：

```go
link, err := storage.TemporaryURL(r, "invoices/1.pdf", 5*time.Minute,
	storage.DownloadAs("Invoice.pdf"),
	storage.ContentType("application/pdf"),
)
```

对于内联预览，请使用`storage.InlineAs("Invoice.pdf")`而不是`storage.DownloadAs("Invoice.pdf")`。

您还可以让浏览器直接将文件上传到磁盘，这样可以防止视频等大文件通过 S3 或 Laravel Cloud 上的应用程序。 `TemporaryUploadURL`返回签名的 URL，以及浏览器必须发送的 HTTP 方法和标头：

```go
upload, err := storage.TemporaryUploadURL(r, "incoming/video.mp4", 5*time.Minute)
if err != nil {
	return web.Fail(err)
}

return web.JSON(map[string]any{
	"url":     upload.URL,
	"method":  upload.Method,
	"headers": upload.Header,
})
```

要要求浏览器发送特定的`Content-Type`消息头，请使用`TemporaryUploadURLWithType`：

```go
upload, err := storage.TemporaryUploadURLWithType(r, "incoming/video.mp4", 5*time.Minute, "video/mp4")
```

此 URL 需要`Content-Type: video/mp4`消息头，但客户端即使在上传文本文件时也可以发送该消息头。如果你的应用仅接受 MP4 视频，请在处理之前验证上传的文件。

<a name="file-paths"></a>
### 文件路径

有些工具仅适用于磁盘上的真实文件，例如图像库或命令行程序。在本地磁盘上，`Path`返回文件在文件系统上的位置，空路径返回磁盘的根目录。对于非本地磁盘，如 S3 或 Laravel Cloud 存储桶，`Path`返回匹配`errors.ErrUnsupported`的错误，因此改为读取那里的文件字节：

```go
path, err := storage.Use("local").Path(r, "imports/orders.csv")
if errors.Is(err, errors.ErrUnsupported) {
	// Read the file's bytes from the bucket instead...
} else if err != nil {
	return web.Fail(err)
}
```

[通读磁盘](#read-through-disks)返回其主磁盘的路径，即使对于迄今为止仅在其后备中存在的文件也是如此，而[模拟的](#testing)磁盘返回其临时目录内的路径。该文件及其父目录都必须存在，因此在将路径传递给写入该目录的程序之前，请确保该目录存在（例如使用`MakeDirectory`）。Laravel 自己的读取和写入拒绝通向磁盘根目录之外的符号链接，但你提供路径的程序会跟随它。

<a name="file-metadata"></a>
### 文件元数据

使用`Size`、`LastModified`和`MimeType`读取文件的其中一个详细信息，或使用`Stat`一次读取所有三个文件的详细信息。`Stat`返回带有`Size`、`ContentType`和`LastModified`字段的`storage.Metadata`：

```go
size, err := storage.Size(r, "reports/monthly.csv")
modified, err := storage.LastModified(r, "reports/monthly.csv")
mimeType, err := storage.MimeType(r, "reports/monthly.csv")

metadata, err := storage.Stat(r, "reports/monthly.csv")
```

由于 MIME 类型来自文件名或存储服务而不是文件字节，因此不要依赖`MimeType`进行安全检查。

<a name="storing-files"></a>
## 存储文件

使用`storage.Put`写入文件，替换该路径中已有的任何文件。例如，这存储了一个 CSV 报告和一个使用[HTTP客户端](http-client.md)获取的头像，其响应的`Body`保存字节：

```go
import (
	"go.laravel.com/httpclient"
	"go.laravel.com/storage"
)

err := storage.Put(r, "reports/monthly.csv", []byte("name,total\nTaylor,42\n"))

avatar, err := httpclient.EnsureSuccessful().Get(r, "https://example.com/avatars/taylor.png")
if err != nil {
	return web.Fail(err)
}

err = storage.Put(r, "avatars/1.png", avatar.Body)
```

<a name="streaming-large-files"></a>
### 流式传输大文件

`Put`将整个文件保存在内存中。对于视频或数据库导出等大文件，请使用`WriteStream`，它会在到达时将`io.Reader`的内容写入存储。例如，此函数来自导入命令[数据流](http-client.md#streaming-responses)将合作伙伴导出到 S3：

```go
package commands

import (
	"context"
	"net/http"

	"go.laravel.com/httpclient"
	"go.laravel.com/storage"
)

func importOrders(ctx context.Context) error {
	export, err := httpclient.EnsureSuccessful().
		Stream(ctx, http.MethodGet, "https://partner.example.com/exports/orders.csv")
	if err != nil {
		return err
	}
	defer export.Body.Close()

	return storage.Use("s3").WriteStream(ctx, "exports/orders.csv", export.Body)
}
```

要从存储中流式传输文件，请按[`ReadStream`](#retrieving-files)打开它。它返回的文件是`io.Reader`，所以你可以直接将它传递给另一个磁盘上的`WriteStream`。

<a name="copying-and-moving-files"></a>
### 复制和移动文件

使用`Copy`和`Move`复制或移动一个磁盘内的文件，或者使用`CopyToDisk`和`MoveToDisk`将文件传输到另一磁盘。 `CopyToDisk`和`MoveToDisk`的最后一个参数是目标磁盘上的路径，或`""`保持相同的路径：

```go
err := storage.Copy(r, "reports/annual.pdf", "archive/annual.pdf")

local := storage.Use("local")
s3 := storage.Use("s3")

err = local.CopyToDisk(r, "reports/annual.pdf", s3, "")

err = local.MoveToDisk(r, "reports/annual.pdf", s3, "archive/annual.pdf")
```

将文件移动到另一个磁盘时会先复制该文件，只有在复制成功后才会删除原始文件。

<a name="file-uploads"></a>
### 文件上传

用户上传的头像和文档等到达[经过验证的结构](validation.md#files)上的`*web.Upload`字段。使用磁盘和目录调用`Store`，以随机生成的名称保存文件，扩展名与其内容相匹配。 `Store`返回存储的路径，以便您可以将其保存到数据库中：

```go
package avatars

import (
	"go.laravel.com/storage"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type UpdateAvatar struct {
	Avatar *web.Upload `json:"avatar"`
}

func (f *UpdateAvatar) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Avatar, rule.Required, rule.Image, rule.Max(2048)),
	)
}

func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdateAvatar]()
	if err != nil {
		return web.Fail(err)
	}

	path, err := form.Avatar.Store(r, storage.Use("public"), "avatars")
	if err != nil {
		return web.Fail(err)
	}

	// Save the path on the user...

	return web.Back()
}
```

要将文件存储在默认磁盘上，请输入`storage.From(r)`。要自行选择文件名，请使用`StoreAs`。例如，此处理函数在需要登录用户的路由上，以用户 ID 命名每个头像：

```go
import (
	"fmt"

	"go.laravel.com/storage"
	"go.laravel.com/web"

	"app/models"
)

func Update(r *web.Request) *web.Response {
	form, err := r.Validate[UpdateAvatar]()
	if err != nil {
		return web.Fail(err)
	}

	user := r.User[models.User]()
	name := fmt.Sprintf("%d.%s", user.ID, form.Avatar.Extension())

	if _, err := form.Avatar.StoreAs(r, storage.Use("public"), "avatars", name); err != nil {
		return web.Fail(err)
	}

	return web.Back()
}
```

`Extension`检查文件的字节而不是客户端发送的名称，因此一旦`Image`规则通过，它始终是图像扩展名，例如`png`或`jpg`。

切勿将上传的`Name`传递给`StoreAs`，因为用户控制该值并可能覆盖其他用户的文件。要了解有关检查上传文件的更多信息，请查看请求指南的[文件](requests.md#files)部分。

<a name="deleting-files"></a>
## 删除文件

使用`storage.Delete`删除文件。删除不存在的路径成功且没有错误：

```go
err := storage.Delete(r, "avatars/1.png")
```

要一次删除多个文件，请将其路径传递给`storage.DeleteMany`。在 S3 和 Laravel Cloud 磁盘上，每个请求最多删除 1,000 个文件：

```go
err := storage.DeleteMany(r, []string{"reports/january.csv", "reports/february.csv"})
```

如果某些文件无法删除，Laravel 仍然删除其他文件并返回`*storage.DeleteError`，其中列出了每个剩余路径及其原因：

```go
err := storage.DeleteMany(r, paths)
if failed, ok := errors.AsType[*storage.DeleteError](err); ok {
	for _, failure := range failed.Failures {
		slog.WarnContext(r, "file not deleted", "path", failure.Path, "error", failure.Err)
	}
}
```

<a name="directories"></a>
## 目录

使用`Files`列出目录中的文件，使用`AllFiles`包含嵌套子目录中的文件。同样，`Directories`和`AllDirectories`列出子目录和嵌套子目录。每个都会返回一个包含您范围内的路径和错误的迭代器：

```go
for path, err := range storage.Files(r, "reports") {
	if err != nil {
		return web.Fail(err)
	}

	// Use the path...
}
```

使用`MakeDirectory`创建一个目录以及任何缺少的父目录，使用`DirectoryExists`检查目录是否存在。使用`DeleteDirectory`删除目录及其所有内容：

```go
err := storage.MakeDirectory(r, "reports/2026")

exists, err := storage.DirectoryExists(r, "reports/2026")

err = storage.DeleteDirectory(r, "reports/2025")
```

<a name="testing"></a>
## 测试

当您构建测试客户端时，将`laraveltest.FakeDisk`个磁盘传递给模拟的磁盘，Laravel 将在测试期间用一个隔离的空临时目录替换每个磁盘，包括`s3`。 `laraveltest.FakeDisk()`没有名字的测试替身默认盘。然后`client.Disk`返回磁盘及其文件的断言：

```go
package feature_test

import (
	"fmt"
	"os"
	"testing"

	"go.laravel.com/laraveltest"
	"go.laravel.com/webtest"

	"app/database/factories"
	"app/tests"
)

func TestUsersCanUploadAnAvatar(t *testing.T) {
	client := tests.New(t, laraveltest.FakeDisk("public"))
	user := client.Create(factories.User)

	avatar, err := os.ReadFile("testdata/avatar.png")
	if err != nil {
		t.Fatal(err)
	}

	client.ActingAs(&user).Upload("/avatar", nil, webtest.File{
		Field:   "avatar",
		Name:    "avatar.png",
		Content: avatar,
	})

	client.Disk("public").AssertExists(fmt.Sprintf("avatars/%d.png", user.ID))
}
```

模拟的磁盘还提供`AssertMissing`和`AssertContents`来检查文件是否不存在或内容是否准确。模拟的磁盘保留其挂载，因此其 URL 仍然有效，并且模拟的 S3 磁盘在`/<name>`处提供其文件。每个测试的测试替身都是一个自己的目录，因此同时运行的测试永远不会共享文件。要了解有关在测试中发送文件的更多信息，请查看测试指南的[上传文件](testing.md#uploading-files)部分。
