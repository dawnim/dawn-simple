# 目录结构

- [简介](#introduction)
- [根目录](#the-root-directory)
    - [`resources`目录](#the-resources-directory)
    - [`storage`目录](#the-storage-directory)
    - [`tests`目录](#the-tests-directory)
- [您的应用程序的包](#your-applications-packages)
    - [配置您的应用程序](#configuring-your-application)
    - [路由、处理函数和中间件](#routes-handlers-and-middleware)
    - [模型](#models)
    - [服务和设置](#services-and-settings)
    - [控制台命令和时间表](#console-commands-and-the-schedule)
    - [事件和监听器](#events-and-listeners)
    - [任务](#jobs)
    - [添加您自己的包](#adding-your-own-packages)

<a name="introduction"></a>
## 简介

新的 Laravel 应用程序已经为您的路由、处理函数、模型和页面组件提供了位置，因此您、您的队友以及与您一起编写代码的代理知道在哪里可以找到每个部分。

当您工作时，会出现一些 Git 忽略的路径：`go build`写入的`app`二进制文件、`node_modules/`、Vite 构建到`public/build/`中的资源、`bootstrap/ssr/`中的 SSR 包以及您的`.env`文件。

<a name="the-root-directory"></a>
## 根目录

| 路径 | 它包含什么 |
| --- | --- |
| `go.mod`, `go.sum` | 你的模块名称和依赖项，包括 Laravel。|
| `main.go` | 你的程序的入口点，用于启动并运行你的应用。|
| `.env` | 你的[环境配置](configuration.md#environment-configuration)，包括你的数据库 URL 和加密密钥。|
| `package.json` | 你的前端依赖项和 npm 脚本（如`npm run dev`）。|
| `vite.config.ts` | Vite 的配置，包括插件、前端入口点以及`npm run check`应用的格式和 lint 规则。|
| `database/migrations/` | 你的申请是[数据库迁移](migrations.md)。|
| `database/schema/` | 你的[模式转储](migrations.md#squashing-migrations)，是`schema:dump`在压缩迁移时生成的。|
| `database/seeders/` | 你的应用的[数据库播种机](seeding.md)用于填充初始或测试数据。|
| `database/factories/` | 你的[模型工厂](factories.md)用于生成测试和种子数据。|
| `bootstrap/`、`routes/`、`handlers/`、`models/`等 | 您的申请是[去包](#your-applications-packages)。 |
| `resources/` | 你的[前端源码](#the-resources-directory)，包括页面组件、视图和样式。|
| `public/` | 公开提供的静态资源，例如`favicon.ico`和`public/build/`中编译的 Vite 包。|
| `storage/` | [生成的应用文件](#the-storage-directory)，比如上传和日志。|
| `bootstrap/ssr/` | `npm run build:ssr`构建的[服务器端渲染](inertia.md#server-side-rendering)包。 |
| `tests/` | 你的[测试](#the-tests-directory)。 |

`go.mod`将你的模块命名为`app`，因此你的包通过以`app`开头的路径（例如`app/models`）相互导入。你添加的目录，如`billing`，将成为包`app/billing`。

<a name="the-resources-directory"></a>
### `resources`目录

`resources`目录保存您的前端源代码，Vite将其构建到`public/build/`中，以及您的视图：

| 路径 | 它包含什么 |
| --- | --- |
| `resources/js/app.tsx` | 您的前端入口点，启动 Inertia。 |
| `resources/js/pages/` | 您的[Inertia](inertia.md)页组件。处理函数按名称渲染一个，因此`inertia.Render("Welcome", ...)`渲染`Welcome.tsx`。 `Error.tsx`呈现您的应用程序的[错误页面](inertia.md#error-pages)。 |
| `resources/views/app.html` | [根视图](inertia.md#the-root-view)，每个页面呈现的 HTML 文档。您的另一个[视图](views.md)也位于`resources/views`中。 |
| `resources/css/app.css` | 您的风格，导入 Tailwind。 |
| `resources/resources.go` | `Views`变量，将`resources/views`嵌入到您的二进制文件中，因此您可以部署单个文件。 |

<a name="the-storage-directory"></a>
### `storage`目录

`storage`目录保存着你的应用程序写入的文件，Git 会忽略里面的内容。 `storage/app/`用于您的应用程序保留的文件，例如上传的文件。 `public`[磁盘](filesystem.md)将其文件存储在`storage/app/public`中，而Laravel[为他们服务](filesystem.md#the-public-disk)将其文件存储在`/storage`中，因此用户可以从`/storage/avatars/1.png`中下载存储在`avatars/1.png`中的头像。 `local`盘保存`storage/app/private`中的私人文件。

在生产中，您通常会将上传存储在对象存储中，因此每个服务器都会看到相同的文件，并且它们在重新部署后仍然存在。 [Laravel Cloud对象存储](filesystem.md#laravel-cloud-object-storage)开箱即用，无需安装任何东西，您也可以通过在`.env`文件中填写`AWS_*`变量来使用任何[S3兼容磁盘](filesystem.md#s3-compatible-disks)。

`storage/logs/`保存`daily`[日志通道](logging.md#channels)的文件。新的应用仅记录到标准错误，因此该目录保持为空，直到你在`.env`文件中将`daily`添加到`LOG_CHANNEL`。

<a name="the-tests-directory"></a>
### `tests`目录

`tests`目录保存着你的[测试](testing.md)。它们位于`tests/feature`中的`feature_test`包中，因此它们通过路径导入你的应用的包，就像你的其他包一样（`app/models`和`app/tests`）。你的应用从两个开始：`welcome_test.go`测试欢迎页面，`api_test.go`测试`/api/version`路由。用`go test ./...`运行它们。正如[刷新数据库](testing.md#refreshing-the-database)所解释的，他们需要一个 PostgreSQL 数据库。

<a name="your-applications-packages"></a>
## 您的应用程序的包

你的大部分代码都位于应用根目录下的 Go 包中。每个包都包含一种代码：`routes`为你的路由文件，`models`为你的模型，依此类推。

<a name="configuring-your-application"></a>
### 配置您的应用程序

`bootstrap/app.go`配置您的应用程序。它的`Options`功能命名您的路由文件、您的视图、您的[数据库驱动程序](database.md#drivers)和您的服务，并将[会话认证](authentication.md)和[Inertia中间件](inertia.md#the-inertia-middleware)添加到您的网络路由中。它还收集您其他包保留的列表，例如`migrations.All`和`commands.All`。每当您[更改默认中间件](middleware.md#customizing-the-defaults)或[自定义错误处理](errors.md#customizing-the-error-handler)时，您都会回到它。

`main.go`用`laravel.Run(bootstrap.Options())`运行该配置。不带任何参数，它为你的应用提供服务，并使用命令名称（如`laravel migrate`），它运行[控制台命令](console.md)。

`tests/tests.go`从相同的`Options`函数开始，因此您的测试运行您发布的应用程序。它的`New`功能应用您的测试环境覆盖`laraveltest.Env`并添加`laraveltest.RefreshDatabase`，这为每个测试提供了自己的数据库。您的测试调用`tests.New(t)`，因此请在其中添加仅测试覆盖和选项，如[配置您的测试](testing.md#configuring-your-tests)所述。

<a name="routes-handlers-and-middleware"></a>
### 路由、处理函数和中间件

`routes`目录存放着你的路由文件。大多数路由属于`web.go`，其路由以会话、加密cookie、[跨站请求伪造保护](csrf.md)和Inertia运行。 `api.go`中的路由是无状态的，Laravel 在其 URI 中添加`/api`前缀，因此`api.go`中的`/version`路由在`/api/version`处响应。 `channels.go`决定谁可以订阅您的私人信息和状态[广播频道](broadcasting.md)。要了解更多信息，请查看路由指南的[默认路由文件](routing.md#the-default-route-files)部分。

路由指向[处理函数](handlers.md)，`handlers`中的函数将请求转化为响应。为每个资源提供自己的包，例如`handlers/posts`用于列出、显示和存储帖子的路由，因此您的路由文件为`posts.Index`和`posts.Store`。您的应用程序以`welcome`包开始，其`Show`处理函数呈现欢迎页面。

你的申请没有[中间件](middleware.md)的套餐。将每个中间件放入其所属功能的包中（例如`app/billing`中的`billing.Subscribed`）。你自己命名为`middleware`的包将与 Laravel 的`middleware`包共享其名称，因此使用这两个包的每个文件都需要一个导入别名。`bootstrap/app.go`[共享数据](inertia.md#shared-data)中的`share`功能每页都有，包括应用的名称和闪现的状态信息。

<a name="models"></a>
### 模型

`models`目录保存着你的[模型](models.md)。模型是一种读取和写入数据库表之一的结构。您的应用程序从`models/user.go`中的`User`模型开始，用于其`users`表，[身份认证](authentication.md)用于登录用户。

<a name="services-and-settings"></a>
### 服务和设置

大多数设置来自您的`.env`文件，因此新应用程序没有配置文件。当你需要改变一些环境变量无法表达的东西时，比如添加一个存储磁盘，你可以在`bootstrap/app.go`中的选项中添加`Configure`功能，如[更改 Laravel 的配置](configuration.md#changing-laravels-configuration)所述。

您的处理函数和工作通常共享您从[自定义配置](configuration.md#your-own-settings)一次构建的服务，例如支付提供商的客户端。 `services/services.go`保存它们：`Services`结构体，构建它的`New`函数，以及从上下文返回它的`From`函数。该结构开始为空。例如添加一个计费客户端，为其添加一个字段，并在`New`中设置该字段：

```go
package services

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/config"

	"app/billing"
)

type Services struct {
	Billing *billing.Client
}

func New(env *config.Env, app *laravel.App) Services {
	return Services{
		Billing: billing.NewClient(
			env.String("STRIPE_KEY"),
			env.String("BILLING_CURRENCY", "usd"),
		),
	}
}

func From(ctx context.Context) *Services {
	return laravel.ServicesOf[*Services](ctx)
}
```

这里`app/billing`代表你自己的一个包。 Laravel 在构建您的应用程序时调用`New`一次，然后[处理函数](handlers.md#handlers-with-dependencies)通过`services.From(r).Billing`到达客户端。让`services/services.go`专注于连接您的依赖项，并将每个集成放在自己的包中，而不是将所有实现放在`services/`中。要了解有关组织服务、避免导入周期以及在普通函数中保持无状态域逻辑的更多信息，请查看[服务指南](services.md)。

`services`是一个自己的包，因为`bootstrap`导入了您的处理函数和任务。如果导入任务`bootstrap`以到达服务，Go 将拒绝导入周期。

> [!WARNING]
> 每个请求都共享`New`构建的服务，因此每个服务必须能够同时从多个 goroutine 中安全使用。将每个请求的值（例如登录用户）作为参数传递给服务的方法，而不是将它们存储在其字段中。

<a name="console-commands-and-the-schedule"></a>
### 控制台命令和时间表

`commands`目录保存着你的[控制台命令](console.md#writing-commands)。 `commands.go`将它们列在`All`中，`schedule.go`保存你的[时间表](scheduling.md)，它以每小时运行`inspire`的示例开始。

您的应用程序以`inspire.go`中的示例`inspire`命令开始，当您运行`laravel inspire`时，该命令会打印鼓舞人心的引言。它可以向您显示命令的形状，因此您可以在编写自己的命令后将其删除。将`commands.go`中的`All`中的`&Inspire{}`以及`schedule.go`中的条目删除。

<a name="events-and-listeners"></a>
### 事件和监听器

`events`目录保存着你的[事件](events.md)。事件是描述应用程序执行的操作的结构，例如`OrderPlaced`。 `listeners`目录保存着响应它们的函数，`listeners.go`将它们列在`All`中。例如，`SendOrderConfirmation`监听器可能会通过电子邮件向每位客户发送收据。您的应用程序以`events/example.go`中的`ExampleEvent`和`listeners/example.go`中的`HandleExample`监听器开始，您可以在编写自己的监听器后将其删除。

<a name="jobs"></a>
### 任务

`jobs`目录保存着你的[队列任务](queues.md#creating-jobs)，`jobs.go`列出了`All`中每种工作类型的值。列表开始为空，`laravel make:job`将其写入的每个任务添加到`jobs.All`。

<a name="adding-your-own-packages"></a>
### 添加您自己的包

随着应用程序的增长，您将编写应用程序尚未包的代码。给每种类型都有自己的包装。这些是常见的：

| 套餐 | 它包含什么 |
| --- | --- |
| `features/` | 你的[功能开关](feature-flags.md#defining-features)。 |
| `lang/` | 你的[翻译](localization.md)，其中`lang.go`嵌入你的二进制文件中。|
| `mails/` | 你的[可邮寄的](mail.md#writing-mailables)。 |
| `notifications/` | 你的[通知](notifications.md#writing-notifications)。 |
| `policies/` | 你的[授权策略](authorization.md#writing-policies)。 |

根据每个包提供的内容来命名，例如`billing`和`billing.Charge`函数，而不是它所包含的代码类型（例如`util`）。将它们放在根目录而不是`internal`目录中，因为没有其他模块导入你的应用。

Laravel 不会查看你的目录，因此它只运行`bootstrap.Options`列出的代码。可邮寄或策略不需要列出，因为您自己的代码会调用它。任务、监听器、命令或功能标志都会这样做，即使它们位于自己的包中。此`FulfillOrder`工作位于您的`store`包中，因此`jobs.All`从那里列出它：

```go
// jobs/jobs.go
package jobs

import "app/store"

var All = []any{
	store.FulfillOrder{},
}
```

> [!WARNING]
> 如果您忘记列出任务，则调度它会返回一个错误，告诉您添加它。但是，如果您忘记列出监听器，Laravel 永远不会调用该监听器，也不会发出任何警告。
