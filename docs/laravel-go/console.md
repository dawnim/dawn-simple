# 控制台

- [简介](#introduction)
- [写入命令](#writing-commands)
    - [参数和选项](#arguments-and-options)
    - [退出状态](#exit-status)
    - [可隔离执行的命令](#isolatable-commands)
- [注册命令](#registering-commands)
- [写入输出](#writing-output)
    - [样式文本](#styled-text)
    - [安静且详细的输出](#quiet-and-verbose-output)
- [提示输入](#prompting-for-input)
    - [验证答案](#validating-answers)
    - [菜单](#menus)
    - [搜索](#searching)
    - [建议和多行答案](#suggestions-and-multiline-answers)
    - [无人值守运行](#running-unattended)
- [显示进度](#showing-progress)
    - [处理集合](#processing-collections)
    - [使用旋转器运行工作](#running-work-with-a-spinner)
- [处理信号](#handling-signals)
    - [长时间运行的命令](#long-running-commands)
- [后台工作](#background-work)
- [测试命令](#testing-commands)

<a name="introduction"></a>
## 简介

并非应用程序中的每个任务都以 HTTP 请求开始。您可能需要每晚导入 CSV 文件、删除过时的草稿或修复生产中的几行。控制台命令从应用程序自己的二进制文件处理这些任务，并可以完全访问您的配置、服务和模型。

不使用命令运行应用程序的二进制文件可以为您的应用程序提供服务。传递命令名称来运行该命令。当您开发时，通过[Laravel CLI](installation.md#installing-the-laravel-cli)运行命令，这会构建您的应用程序，然后运行您命名的命令：

```shell
laravel serve                 # serve the application
laravel route:list            # run a command
laravel list                  # list every command
laravel help route:list       # show a command's help
```

在生产中，你运行使用相同参数构建的二进制文件，例如`./app migrate --force`。

每个命令都会接收一个承载您的应用程序的上下文，因此`config.From(ctx)`、您的数据库查询和您的[日志通道](logging.md)就像在处理函数中一样工作。由于没有传入的 HTTP 请求，因此命令没有会话或 cookie。

<a name="writing-commands"></a>
## 写入命令

除了内置命令之外，您还可以编写自己的命令。新的应用程序将每个命令保存在`commands`包中自己的文件中。要启动新命令，请使用您要输入的名称运行`make:command`来运行它：

```shell
laravel make:command posts:prune
```

`make:command`写入`commands/prune_posts.go`并将命令添加到`commands/commands.go`中的`All`列表中，即您的应用程序[寄存器](#registering-commands)。命令是一种带有`Name`的类型，您可以键入该命令来运行它，还有一个`Description`（显示`list`和`--help`），以及一个`Run`方法（执行该操作）。例如，此命令删除一段时间内无人编辑的草稿：

```go
package commands

import (
	"context"
	"flag"

	"go.laravel.com/console"
	"go.laravel.com/date"
	"go.laravel.com/db"
)

// PrunePosts deletes stale drafts.
type PrunePosts struct {
	days int
}

func (*PrunePosts) Name() string        { return "posts:prune" }
func (*PrunePosts) Description() string { return "Delete drafts that nobody has edited in a while" }

func (p *PrunePosts) Flags(flags *flag.FlagSet) {
	flags.IntVar(&p.days, "days", 30, "Delete drafts last edited more than this many `days` ago")
}

func (p *PrunePosts) Run(ctx context.Context, c *console.Console) error {
	cutoff := date.Now(ctx).AddDate(0, 0, -p.days)

	deleted, err := db.Table("posts").
		WhereNull("published_at").
		Where("updated_at", "<", cutoff).
		Delete(ctx)
	if err != nil {
		return err
	}

	c.Successf("Deleted %d drafts.", deleted)

	return nil
}
```

一旦命令出现在`All`列表中，您就可以运行它并阅读它的帮助：

```shell
laravel posts:prune --days=90
laravel posts:prune --help
```

`Run`接收的`ctx`承载您的应用程序，就像`r`在处理函数中所做的那样，因此您使用`ctx`运行的查询使用您的应用程序的数据库。 `services.From(ctx)`返回您的应用程序自己的[服务](services.md)，例如支付提供商的客户端。 `*console.Console`、`c`写命令的[输出](#writing-output)并询问其[问题](#prompting-for-input)。

<a name="arguments-and-options"></a>
### 参数和选项

`Flags`方法在标准`flag.FlagSet`上声明命令的选项，通常绑定到命令的字段，就像上面的`--days`绑定到`p.days`一样。 Laravel 在调用`Run`之前解析选项并在`--help`中列出它们。每次运行都从您声明的默认值开始，因此一次运行中设置的选项不会延续到下一次运行。如果命令没有选项，则省略`Flags`。

有时，命令需要非选项的值，例如要发布的帖子的 ID。 Laravel 将选项后面的参数放在`c.Args`中。用`Arguments`方法描述它们，因此`--help`列出它们，当缺少必需的参数时，Laravel 会以状态 2 退出。此命令发布其收到的 ID 的帖子，并接受`--force`开关以再次发布已发布的帖子：

```go
package commands

import (
	"context"
	"flag"

	laravel "go.laravel.com"
	"go.laravel.com/console"
	"go.laravel.com/date"
	"go.laravel.com/db"
)

// PublishPosts publishes draft posts.
type PublishPosts struct {
	force bool
}

func (*PublishPosts) Name() string        { return "posts:publish" }
func (*PublishPosts) Description() string { return "Publish draft posts" }

func (p *PublishPosts) Flags(flags *flag.FlagSet) {
	flags.BoolVar(&p.force, "force", false, "Publish posts that are already published again")
}

func (*PublishPosts) Arguments() []laravel.Argument {
	return []laravel.Argument{
		{Name: "ID", Description: "The IDs of the posts to publish", Required: true, Many: true},
	}
}

func (p *PublishPosts) Run(ctx context.Context, c *console.Console) error {
	posts := db.Table("posts").WhereIn("id", c.Args)
	if !p.force {
		posts = posts.WhereNull("published_at")
	}

	published, err := posts.Update(ctx, db.Values{"published_at": date.Now(ctx)})
	if err != nil {
		return err
	}

	c.Successf("Published %d posts.", published)

	return nil
}
```

```shell
laravel posts:publish 3 7 12 --force
```

如果没有`Arguments`方法，命令不接受任何参数，Laravel 会拒绝它收到的任何参数。每个命令还接受`-q`、`-v`、`-vv`和`-vvv`作为其[输出](#quiet-and-verbose-output)，`-n`作为其[提示](#running-unattended)，以及`-h`作为其帮助，因此您的命令无法声明具有这些名称的选项。

<a name="exit-status"></a>
### 退出状态

`Run`返回`nil`的命令以状态 0 退出。如果`Run`返回错误或 panic，Laravel 打印错误，[报告](errors.md#reporting-errors)通过你的报告挂钩打印错误，并以状态 1 退出。因此，如果每晚导入无法到达它读取的服务器，错误将到达你的错误跟踪器以及 cron 日志，并且在返回之前你不需要自己报告。命令行上的错误（例如，命令没有选项）会以状态 2 退出并显示命令的用法。

有时，运行命令的脚本需要自己的状态，例如在发现问题时以 3 退出的检查。返回`console.Exit`和状态，Laravel 会以该状态退出，不再打印或报告任何内容：

```go
if len(problems) > 0 {
	c.Errorf("%d posts have broken links.", len(problems))

	return console.Exit(3)
}
```

<a name="isolatable-commands"></a>
### 可隔离执行的命令

有时你可能希望确保一次只能运行一个命令的一个实例。例如，如果你的夜间清理仍在运行，你可能想跳过第二次清理。为了让调用者隔离运行`posts:prune`，在`PrunePosts`中添加一个`Isolation`方法：

```go
func (*PrunePosts) Isolation([]string) console.Isolation {
	return console.Isolation{}
}
```

Laravel 自动为命令添加`--isolated`选项。不需要在`Flags`中声明。当你使用`--isolated`运行命令时，Laravel 尝试使用应用的默认缓存存储获取[原子锁](cache.md#atomic-locks)：

```shell
laravel posts:prune --isolated
```

如果另一个实例持有锁，Laravel 打印`The [posts:prune] command is already running.`并跳过`Run`。如果没有`--isolated`，则命令正常运行，无需检查或获取锁。

> [!WARNING]
> 要跨进程或服务器协调锁定，请将每个实例配置为使用相同的[缓存存储](cache.md#configuration)和前缀。新应用使用`database`商店。你也可以使用`redis`。`memory`仅存储在单个进程内运行的坐标。

如果你希望命令在每次运行时都获取锁，而不需要调用者传递`--isolated`，请将`Always`设置为`true`：

```go
func (*PrunePosts) Isolation([]string) console.Isolation {
	return console.Isolation{Always: true}
}
```

<a name="customizing-the-exit-code"></a>
#### 自定义退出码

默认情况下，由于另一个实例持有锁而跳过 Laravel 的命令会以状态`0`（成功）退出。如果脚本或监控任务需要知道 Laravel 跳过了该命令，请在`0`和`255`之间传递自定义退出代码：

```shell
laravel posts:prune --isolated=12
```

<a name="lock-id"></a>
#### 锁标识

默认情况下，Laravel 使用锁的命令名称，无论其参数如何。有时你可能希望允许不同输入并发运行。例如，你可以让两个团队同时导入用户，同时防止同一团队重复导入。

Laravel 在解析标志并检查所需参数后调用`Isolation`。你可以使用命令的字段或传递给`Isolation`的位置参数来选择锁 ID。例如，在`users:import`命令中，使用所需的团队 ID 作为锁 ID：

```go
func (*ImportUsers) Arguments() []laravel.Argument {
	return []laravel.Argument{
		{Name: "TEAM", Description: "The team to import", Required: true},
	}
}

func (*ImportUsers) Isolation(args []string) console.Isolation {
	return console.Isolation{Always: true, ID: args[0]}
}
```

<a name="lock-expiration"></a>
#### 锁的有效期

Laravel 命令完成后立即释放锁定，即使它返回错误。如果进程在释放锁之前停止，则锁会在一小时后自动过期。

要更改有效期，请将`ExpiresAfter`设置为`time.Duration`。选择比命令的预期运行时间更长的持续时间，因为一旦锁定到期，另一个实例就可以启动：

```go
func (*ImportUsers) Isolation(args []string) console.Isolation {
	return console.Isolation{
		Always:       true,
		ID:           args[0],
		ExpiresAfter: 15 * time.Minute,
	}
}
```

<a name="registering-commands"></a>
## 注册命令

您的应用程序在`commands/commands.go`中列出其命令，`make:command`将每个新命令添加到列表末尾。当您手写命令时，请自行将其添加到`All`中：

```go
var All = []laravel.Command{
	&PrunePosts{},
	&PublishPosts{},
}
```

`bootstrap/app.go`通过`Commands`选项注册列表：

```go
func Options() laravel.Options {
	return laravel.Options{
		// ...
		Commands: commands.All,
	}
}
```

`list`命令在 Laravel 旁边显示你的命令，按冒号之前的前缀分组（如`posts`）。如果你经常运行某个命令，你也可以为其输入一个较短的名称。添加`Aliases`方法，列出其他名称，命令的帮助会显示它们：

```go
func (*PublishPosts) Aliases() []string { return []string{"publish"} }
```

[套餐](packages.md#commands)也可以添加命令。如果您的命令之一与包的命令同名，则您的命令将替换包的命令。如果它与 Laravel 的命令之一或您自己的另一个命令具有相同的名称或别名，则应用程序将拒绝启动，并且错误将命名重复的命令。

要定期运行控制台命令，请在[任务调度程序](scheduling.md)中配置它们。

<a name="writing-output"></a>
## 写入输出

当命令起作用时，它会告诉运行它的人它正在做什么以及它做了什么。每条消息都以彩色标记开头。消息转到标准错误，命令的结果（例如`Line`和`Table`输出）转到标准输出，因此通过管道传输命令输出的脚本仅获取其结果：

```go
c.Info("Importing users...")
c.Step("Reading users.csv...")
c.Success("Imported.")

c.Warn("Skipping a duplicate.")
c.Error("Could not read users.csv.")
```

使用`Line`写入一行纯文本，使用`NewLine`写入空行：

```go
c.Line("Import complete.")
c.NewLine()
c.Line("Next steps...")
```

`Table`将标题下的行写入标准输出，包装单元格以适合终端的宽度。要按单元格的值（例如状态）为其着色，请将其传递到`Paint`并发出音调：`console.Success`、`console.Warning`、`console.Error`、`console.Info`、`console.Accent`或`console.Muted`。列仍然排列：

```go
c.Table([]string{"Invoice", "Status"}, [][]string{
	{"1024", c.Paint(console.Success, "Paid")},
	{"1025", c.Paint(console.Warning, "Overdue")},
})
```

每种方法都有一个以`f`结尾的版本，其消息格式与`fmt.Sprintf`相同：

```go
c.Successf("Imported %d users.", imported)
c.Linef("%d rows skipped", skipped)
```

要显示标题消息块（例如安装后的后续步骤），请使用`Note`：

```go
c.Note("Next steps", "Review your configuration, then run the import.")
```

如果您使用写入`io.Writer`的库，例如`encoding/csv`写入器，请传递`c.Stdout()`。

<a name="styled-text"></a>
### 样式文本

要设置线条部分的样式，请使用`Markup`。标签接受以分号分隔的`fg`、`bg`和`options`，`</>`关闭标签：

```go
c.Markup("<fg=black;bg=cyan> Notice </> <fg=emerald-400;options=bold>Ready</>")

name, err := c.Ask(ctx, "What is your name?")
if err != nil {
	return err
}

c.Markup("<fg=sky-400>Hello, " + console.Escape(name) + ".</>")
```

颜色接受 ANSI 名称 (`red`)、[Tailwind CSS 颜色](https://tailwindcss.com/docs/colors) (`emerald-400`) 或十六进制代码 (`#ff8800`)。始终将你没有写的文本（如上面用户的回答）扩展包在`console.Escape`中，因此文本中的`<`不会被读取为标签。当输出不是终端时，`Markup`写入不带样式的文本。

<a name="quiet-and-verbose-output"></a>
### 安静且详细的输出

每个命令接受`--quiet`（`-q`）和`--verbose`（`-v`）选项。重复`-v`最多 3 次以了解更多详细信息：

```shell
laravel users:import -v
laravel users:import -vvv
laravel users:import --quiet
```

使用`Verbose`、`VeryVerbose`和`Debug`或其以`f`结尾的版本编写仅显示更多细节的行。仅当该人通过该级别或更高级别时才打印每行：

```go
c.Info("Importing users...")
c.Verbose("Reading users.csv")
c.VeryVerbose("Checking each user record")
c.Debug("Using the CSV importer")
```

| 选项 | 显示输出 |
| --- | --- |
| `-q`, `--quiet` | `c.Error`仅限命令失败。 |
| 无 | 标准消息、结果和进度。 |
| `-v` | 添加`Verbose`行。 |
| `-vv` | 添加`VeryVerbose`行。 |
| `-vvv` | 添加`Debug`行。 |

当计算一个细节的成本很高时，例如运行查询的计数，请首先将`c.Verbosity`与级别进行比较，因此查询仅在该行显示时运行：

```go
if c.Verbosity >= console.Verbose {
	count, err := db.Table("users").Count(ctx)
	if err != nil {
		return err
	}

	c.Verbosef("%d users before the import", count)
}
```

<a name="prompting-for-input"></a>
## 提示输入

当命令需要运行它的人的答案（例如，新用户的姓名和邮箱地址）时，你可以询问它们。使用`Ask`表示文本，使用`Secret`表示在键入时保持隐藏的输入（如密码），使用`Confirm`表示是或否问题：

```go
package commands

import (
	"context"

	"go.laravel.com/console"
	"go.laravel.com/db"
	"go.laravel.com/hash"
)

// CreateUser creates a user.
type CreateUser struct{}

func (*CreateUser) Name() string        { return "user:create" }
func (*CreateUser) Description() string { return "Create a user" }

func (*CreateUser) Run(ctx context.Context, c *console.Console) error {
	name, err := c.Ask(ctx, "What is the user's name?", console.Required())
	if err != nil {
		return err
	}

	email, err := c.Ask(ctx, "What is their email address?", console.Required())
	if err != nil {
		return err
	}

	password, err := c.Secret(ctx, "Choose a password", console.Required())
	if err != nil {
		return err
	}

	create, err := c.Confirm(ctx, "Create the user?", true)
	if err != nil || !create {
		return err
	}

	hashed, err := hash.Make(ctx, password)
	if err != nil {
		return err
	}

	err = db.Table("users").Insert(ctx, db.Values{"name": name, "email": email, "password": hashed})
	if err != nil {
		return err
	}

	c.Success("User created.")

	return nil
}
```

`Ask`和`Secret`返回`string`，`Confirm`返回`bool`。 `Confirm`的最后一个参数是按 Enter 键得到的答案。要为`Ask`提供一个人们可以通过按 Enter 接受的默认值，请传递`console.Default`：

```go
queue, err := c.Ask(ctx, "Which queue?", console.Default("default"))
```

每个提示都会获取命令的上下文，因此如果用户在提示期间按 Ctrl+C，则提示会返回上下文的错误。返回该错误会退出状态为 130 的命令，而不报告错误。

对于在生产中运行之前应暂停的破坏性命令，请使用命令的`--force`标志调用`ConfirmToProceed`。当`APP_ENV`为`production`且`force`为`false`时，Laravel 警告应用正在生产中并要求确认，默认为否，如果用户拒绝，则在打印`"Command cancelled."`后返回`false`：

```go
ok, err := c.ConfirmToProceed(ctx, p.force)
if err != nil {
	return err
}
if !ok {
	return console.Exit(1)
}
```

<a name="validating-answers"></a>
### 验证答案

通过`console.Required()`拒绝空答案。对于您自己的规则，请传递`console.Validate`以及一个在答案无效时返回错误的函数。提示会显示错误消息并再次询问，直到该人给出有效答案：

```go
email, err := c.Ask(ctx, "What is their email address?",
	console.Placeholder("you@example.com"),
	console.Required(),
	console.Validate(func(email string) error {
		if !strings.Contains(email, "@") {
			return errors.New("Enter an email address.")
		}

		return nil
	}),
)
```

`console.Placeholder`在空答案中显示暗淡的示例文本，而不使示例成为答案。`console.Hint`在问题下方显示一行，解释答案的含义：

```go
email, err := c.Ask(ctx, "What is their email address?",
	console.Hint("We'll send the welcome email here."),
)
```

<a name="menus"></a>
### 菜单

当答案必须是几个值之一（例如环境）时，显示菜单。 `Choice`要求一个选择，该人用箭头键选择并返回它。 `MultiChoice`让对方用空格键选择几个，然后按照你列出的顺序返回：

```go
env, err := c.Choice(ctx, "Which environment?", []string{"production", "staging"},
	console.Default("staging"),
)
if err != nil {
	return err
}

roles, err := c.MultiChoice(ctx, "Which roles?", []string{"admin", "editor", "viewer"},
	console.Defaults("editor"),
)
```

默认必须是选项之一，`console.Defaults`列出`MultiChoice`开头的选项。将`console.Searchable()`添加到任一菜单中，让用户通过键入来过滤选项，添加`console.Required()`以使`MultiChoice`需要至少一个选择。

当您希望选项的标签与其返回的值不同时，例如您自己的环境常量或记录名称旁边的记录 ID，请将`console.Item`值传递给`c.Select`。每个项目都有`Select`返回的`Value`，菜单显示的`Label`，以及标签旁边显示为灰色的可选`Hint`：

```go
type Environment int

const (
	Production Environment = iota + 1
	Staging
)

env, err := c.Select(ctx, "Which environment?", []console.Item[Environment]{
	{Value: Production, Label: "Production", Hint: "Live customer traffic"},
	{Value: Staging, Label: "Staging", Hint: "Testing environment"},
}, console.Default(Staging))
```

`c.MultiSelect`对多个选择做同样的事情并返回它们的值。默认值和验证函数采用项目的值（如`Staging`）而不是它们的标签。

<a name="searching"></a>
### 搜索

可搜索的菜单会过滤内存中已有的选项，因此从数千个用户中选择一个用户意味着首先加载每个用户。当用户键入时，使用`c.Search`查询选项。Laravel 使用当前查询调用你的函数，在提示符打开时以空字符串开头，并列出它返回的`console.Item`结果。与`c.Select`一样，`c.Search`返回所选项目的`Value`：

```go
userID, err := c.Search(ctx, "Which user?", func(ctx context.Context, query string) ([]console.Item[int64], error) {
	users, err := model.Query[models.User]().
		WhereContains("name", query).
		Limit(10).
		Get(ctx)
	if err != nil {
		return nil, err
	}

	items := make([]console.Item[int64], len(users))
	for i, user := range users {
		items[i] = console.Item[int64]{Value: user.ID, Label: user.Name, Hint: user.Email}
	}

	return items, nil
}, console.Placeholder("Search by name..."))
```

Laravel 等待每次搜索完成后再重新绘制提示，因此限制结果数量并保持查询快速。如果你的搜索函数返回错误，`c.Search`将关闭提示并返回该错误。你也可以通过`console.Hint`和`console.Validate`来引导用户或在接受之前检查所选值：

```go
userID, err := c.Search(ctx, "Which user?", findUsers,
	console.Hint("Search by name or email."),
	console.Validate(func(id int64) error {
		if id == 1 {
			return errors.New("That user is protected.")
		}

		return nil
	}),
)
```

搜索提示不接受`console.Default`，所以当命令[无人值守运行](#running-unattended)时会失败。也接受该值作为标志或位置参数，并且仅在省略时提示。

<a name="suggestions-and-multiline-answers"></a>
### 建议和多行答案

`Ask`可以在用户输入时建议答案，可以从带有`console.Suggest`的固定列表中，或者根据迄今为止用`console.SuggestFunc`输入的内容的函数来建议答案。 Tab 采用突出显示的建议：

```go
language, err := c.Ask(ctx, "Which language?", console.Suggest("Go", "Python", "TypeScript"))
if err != nil {
	return err
}

emails, err := db.Table("users").Pluck[string](ctx, "email")
if err != nil {
	return err
}

email, err := c.Ask(ctx, "Which user?", console.SuggestFunc(func(input string) []string {
	var matches []string
	for _, email := range emails {
		if strings.HasPrefix(email, input) {
			matches = append(matches, email)
		}
	}

	return matches
}))
```

建议不会限制用户可以输入的内容，因此如果答案必须与已知选项匹配，请添加`console.Validate`。该函数在用户按下的每个键上运行，因此首先加载它需要的内容，因为此命令加载`emails`，而不是查询函数内的数据库。

如果答案较长，请添加`console.Multiline()`。按 Enter 键开始一个新行，然后按 Escape 键显示整个答案，然后按 Enter 键提交：

```go
description, err := c.Ask(ctx, "Describe your project", console.Multiline())
```

<a name="running-unattended"></a>
### 无人值守运行

当部署脚本或 cron 任务运行你的命令时，没有人会回答其提示。通过`--no-interaction`（`-n`），每个提示都使用其默认值。Laravel 当标准输入不是终端时执行相同的操作。如果默认值缺失或验证失败，提示将返回一个错误，指出问题的名称。为每个提示提供有效的默认值，或提供一个跳过它的选项，因为`migrate --force`会跳过其确认。

由于`--quiet`不会自行关闭提示，因此请传递两个选项以实现完全无人值守的运行：

```shell
laravel user:create --quiet --no-interaction
```

<a name="showing-progress"></a>
## 显示进度

当命令处理数千条记录时，进度条会显示运行该命令的人员工作进度。当您知道项目总数时，请使用进度条；当您不知道时，请使用微调器。例如，此命令在推进进度条的同时删除未发布的草稿：

```go
package commands

import (
	"context"

	"go.laravel.com/console"
	"go.laravel.com/model"

	"app/models"
)

// PrunePosts deletes unpublished drafts.
type PrunePosts struct{}

func (*PrunePosts) Name() string        { return "posts:prune" }
func (*PrunePosts) Description() string { return "Delete every unpublished draft" }

func (*PrunePosts) Run(ctx context.Context, c *console.Console) error {
	drafts, err := model.Query[models.Post]().WhereNull("published_at").Get(ctx)
	if err != nil {
		return err
	}

	bar := c.Progress(len(drafts), "Deleting drafts...")

	for _, draft := range drafts {
		if err := model.Delete(ctx, &draft); err != nil {
			bar.Fail("Couldn't delete the drafts.")

			return err
		}

		bar.Advance(1)
	}

	bar.Finish("Drafts deleted.")

	return nil
}
```

旋转器遵循相同的生命周期，但没有总计数：

```go
spinner := c.Spinner("Loading users...")

users, err := model.Query[models.User]().Get(ctx)
if err != nil {
	spinner.Fail("Couldn't load the users.")

	return err
}

spinner.Finish("Users loaded.")
```

调用`Message`可以更改显示屏的标签，调用`Hint`可以在其下方显示暗淡的文本。用`Finish`、`Cancel`或`Fail`结束每个进度条或旋转器。这些方法只会改变终端显示的内容，因此从`Run`返回错误也会使命令失败。你可以同时从多个 goroutine 中调用`Advance`。

当显示进度条或旋转器时，你的命令写入的消息（如`c.Warn`）出现在其上方。在开始提问之前询问任何问题，并一次展示一个。当输出不是终端时（例如在日志文件中），进度条仅显示其结尾的消息。

<a name="processing-collections"></a>
### 处理集合

`c.ProgressEach`为切片的每一项运行一个函数，并在每一项后推进进度条。这是`posts:prune`和`ProgressEach`的写法：

```go
drafts, err := model.Query[models.Post]().WhereNull("published_at").Get(ctx)
if err != nil {
	return err
}

return c.ProgressEach(
	"Deleting drafts...",
	drafts,
	func(draft models.Post, bar *console.Progress) error {
		bar.Message("Deleting " + draft.Title + "...")

		return model.Delete(ctx, &draft)
	},
)
```

如果函数返回错误，`ProgressEach`立即停止，进度条失败，并返回错误。

<a name="running-work-with-a-spinner"></a>
### 使用旋转器运行工作

使用`c.Spin`在函数运行时显示旋转器并返回函数返回的内容：

```go
users, err := c.Spin("Loading users...", func() ([]models.User, error) {
	return model.Query[models.User]().Get(ctx)
})
```

如果函数返回错误，则微调器显示失败并且`Spin`返回错误。

要在一个标题下同时显示多个进度条和旋转器（例如，对于在其自己的 goroutine 中运行的工作），请从`c.ProgressGroup`返回的`*console.ProgressGroup`开始，然后以`Finish`结束该组。

<a name="handling-signals"></a>
## 处理信号

当有人按下 Ctrl+C 或进程管理器发送`SIGTERM`时，操作系统会向您的命令发送信号。默认情况下，Laravel 会结束`Run`接收的上下文，因此正在进行的查询失败。如果您的命令返回包含上下文错误的错误，它将以状态 130 退出并不再打印任何内容，然后按第二个 Ctrl+C 立即结束该过程。

有时命令不应在步骤中途停止。要在退出之前完成当前的工作单元，请捕获信号。在`Signals`方法中列出信号，Laravel 将它们发送到`c.Signals`而不是结束命令的上下文，因此您可以在安全检查点停下来。 `console.ShutdownSignals()`返回当前平台的标准关闭信号（Unix 上为`os.Interrupt`和`SIGTERM`，Windows 上为`os.Interrupt`）。例如，此命令一次删除一百个草稿，并在完成当前页面后停止：

```go
package commands

import (
	"context"
	"os"

	"go.laravel.com/console"
	"go.laravel.com/db"
)

// PrunePosts deletes unpublished drafts.
type PrunePosts struct{}

func (*PrunePosts) Name() string         { return "posts:prune" }
func (*PrunePosts) Description() string  { return "Delete every unpublished draft" }
func (*PrunePosts) Signals() []os.Signal { return console.ShutdownSignals() }

func (*PrunePosts) Run(ctx context.Context, c *console.Console) error {
	for {
		ids, err := db.Table("posts").
			WhereNull("published_at").
			OrderBy("id").
			Limit(100).
			Pluck[int64](ctx, "id")
		if err != nil || len(ids) == 0 {
			return err
		}

		if _, err := db.Table("posts").WhereIn("id", ids).Delete(ctx); err != nil {
			return err
		}

		select {
		case <-c.Signals:
			c.Info("Stopped. Run the command again to delete the rest.")

			return console.Exit(130)
		default:
		}
	}
}
```

捕获信号不会停止命令或更改其退出状态，第二次 Ctrl+C 也不会结束进程。中断时返回`console.Exit(130)`遵循 Ctrl+C 的标准 shell 约定，因此调用脚本知道工作尚未完成。当信号到达并等待应答时，提示仍然会停止，并且命令以状态 130 退出。

`os.Interrupt`在每个平台上处理Ctrl+C。在 Unix 上，您还可以捕获`syscall.SIGTERM`、`syscall.SIGHUP`、`syscall.SIGQUIT`、`syscall.SIGUSR1`和`syscall.SIGUSR2`。

<a name="long-running-commands"></a>
### 长时间运行的命令

`serve`、`queue:work`等命令或您自己的 feed poller 运行直到它们停止。用`select`等待上下文，上下文结束时返回。默认情况下，Laravel 在其整个生命周期内运行[痕迹](tracing.md)个范围内的每个命令。对于永不退出的命令，该跨度将永远保持打开状态，并将该命令的所有工作分组到单个未完成的跟踪中。添加一个返回`true`的`LongRunning`方法，命令运行时不带跨度：

```go
package commands

import (
	"context"
	"time"

	"go.laravel.com/console"

	"app/feeds"
)

// WatchFeeds fetches new posts until it's stopped.
type WatchFeeds struct{}

func (*WatchFeeds) Name() string        { return "feeds:watch" }
func (*WatchFeeds) Description() string { return "Fetch new posts from every feed until stopped" }
func (*WatchFeeds) LongRunning() bool   { return true }

func (*WatchFeeds) Run(ctx context.Context, c *console.Console) error {
	ticker := time.NewTicker(5 * time.Minute)
	defer ticker.Stop()

	for {
		if err := feeds.Refresh(ctx); err != nil {
			return err
		}

		select {
		case <-ctx.Done():
			return nil
		case <-ticker.C:
		}
	}
}
```

当工作只需要按照时间表进行时，[时间表](scheduling.md)即可，这样您就不需要流程管理器来保持命令运行。

如果长时间运行的命令在内存中保存需要定期维护的状态，例如刷新到数据库的计数器，请通过添加返回`true`的`WithTicks`方法来为该命令启用应用程序的[周期性任务](tasks.md#ticks)：

```go
func (*WatchFeeds) LongRunning() bool { return true }
func (*WatchFeeds) WithTicks() bool   { return true }
```

在这些刻度中，`laravel.CurrentHost(ctx)`报告`HostCommand`，`Command`设置为`"feeds:watch"`，并且任何带有`RunOnShutdown`的刻度在命令退出时运行最后一次。

<a name="background-work"></a>
## 后台工作

控制台命令和[计划任务](scheduling.md)可以通过将它们的`ctx`传递给`laravel.Background`来启动[背景工作](context.md#background-work)，就像处理函数调用`r.Background`一样。当命令返回时，Laravel 会等待后台工作完成，然后进程退出。例如，此命令在后台宣布向 webhook 发布帖子：

```go
package commands

import (
	"context"

	laravel "go.laravel.com"
	"go.laravel.com/console"
	"go.laravel.com/httpclient"
	"go.laravel.com/model"

	"app/models"
)

// AnnouncePost announces a published post.
type AnnouncePost struct{}

func (*AnnouncePost) Name() string        { return "posts:announce" }
func (*AnnouncePost) Description() string { return "Announce a post to the newsletter service" }

func (*AnnouncePost) Arguments() []laravel.Argument {
	return []laravel.Argument{
		{
			Name:        "ID",
			Description: "The ID of the post to announce",
			Required:    true,
		},
	}
}

func (*AnnouncePost) Run(ctx context.Context, c *console.Console) error {
	post, err := model.Find[models.Post](ctx, c.Args[0])
	if err != nil {
		return err
	}

	laravel.Background(ctx, func(ctx context.Context) error {
		_, err := httpclient.JSON(map[string]any{"post_id": post.ID, "title": post.Title}).
			EnsureSuccessful().
			Post(ctx, "https://example.com/webhooks/announcements")

		return err
	})

	c.Successf("Announcing %q.", post.Title)

	return nil
}
```

Laravel 等待`SERVER_SHUTDOWN_TIMEOUT`（默认 20 秒），然后取消任何仍在运行的工作的上下文。记录后台工作的错误和紧急情况，而不更改命令的退出状态。

<a name="testing-commands"></a>
## 测试命令

要测试命令，请使用[`laraveltest.New`](testing.md#configuring-your-tests)构建一个测试客户端，然后将命令行（`laravel`后面的部分）传递给其`Command`方法：

```go
package feature_test

import (
	"testing"

	"go.laravel.com/date"
	"go.laravel.com/db"

	"app/tests"
)

func TestPruningDeletesOnlyStaleDrafts(t *testing.T) {
	client := tests.New(t)
	now := date.Now(client.Context())

	err := db.Table("posts").Insert(client.Context(),
		db.Values{"title": "Old draft", "updated_at": now.AddDate(0, -2, 0)},
		db.Values{"title": "Older draft", "updated_at": now.AddDate(0, -3, 0)},
		db.Values{"title": "New draft", "updated_at": now},
	)
	if err != nil {
		t.Fatal(err)
	}

	client.Command("posts:prune --days=30").
		AssertSuccessful().
		AssertErrorOutputContains("Deleted 2 drafts.")

	client.AssertDatabaseMissing("posts", db.Values{"title": "Old draft"})
	client.AssertDatabaseHas("posts", db.Values{"title": "New draft"})
}
```

该命令在测试进程中与测试客户端的数据库一起运行，因此它会看到测试创建的行。Laravel 分别捕获标准输出和标准错误。来自`Line`和`Table`的结果转到标准输出（`AssertOutputContains`），而消息（来自`Info`、`Success`、`Warn`和`Error`）和错误`Run`返回到标准错误（`AssertErrorOutputContains`）。用`AssertOutputMissing`、`AssertErrorOutputMissing`、`AssertNoOutput`检查有无输出，用`AssertExitCode`、`AssertFailed`检查退出状态。

`Command`以空格分割命令行，并将一组单词引用为一个参数。要传递精确的参数字符串，请使用`CommandArgs`：

```go
client.CommandArgs([]string{"posts:publish", "42", "--force"}).AssertSuccessful()
```

要测试提示，请按照命令询问的顺序为每个问题传递`laraveltest.Answer`：

```go
client.Command("user:create",
	laraveltest.Answer("What is the user's name?", "Taylor"),
	laraveltest.Answer("What is their email address?", "taylor@laravel.com"),
	laraveltest.Answer("Choose a password", "secret-password"),
	laraveltest.Answer("Create the user?", "yes"),
).AssertSuccessful()
```

用逗号分隔选项回答`MultiChoice`（如`"admin, editor"`），用项目标签回答`Select`或`MultiSelect`（如`"Staging"`），以及用`\n`连接的多行提示。对于`c.Search`提示，传递`laraveltest.AnswerSearch`以及要运行的查询以及要选择的结果的标签或从 1 开始的位置：

```go
client.Command("users:ban",
	laraveltest.AnswerSearch("Which user?", "tay", "Taylor Otwell"),
	laraveltest.Answer("Ban this user?", "yes"),
).AssertSuccessful()
```

当命令询问下一个答案不适合的问题，或者从未询问你回答的问题时，测试失败。如果没有任何答案，每个提示都会采用默认值，如`-n`。

要测试信号陷阱，请发送带有`laraveltest.Signal`的模拟信号：

```go
client.Command("posts:prune", laraveltest.Signal(os.Interrupt)).
	AssertExitCode(130).
	AssertErrorOutputContains("Stopped.")
```

> [!WARNING]
> 命令在测试中也会实际执行。例如运行`key:generate`时没有指定`--show`，就会写入`.env`文件。`serve`直到其上下文结束才会返回，因此测试路由时请使用[HTTP 测试](testing.md#making-requests)。
