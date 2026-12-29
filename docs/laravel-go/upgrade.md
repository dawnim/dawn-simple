# 版本升级指南

本指南按版本记录 Laravel Go（`go.laravel.com`）中不兼容的 API 变更、默认行为变化以及需要迁移的重点内容。

跨多个版本升级时，请从当前版本的下一版开始，依次完成各版本的升级步骤，直到目标版本。

---

<a name="v0-7-0"></a>
## v0.7.0

### 不兼容的 API 变更

#### 十进制数不再支持 `==` 比较

`numeric.Decimal` 已不支持 `==` 比较，因为它可能将相等的金额判为不相等。直接比较两个十进制数或将它们用作 map 键的代码将无法编译，含有 `Decimal` 字段的结构体也一样。请改用 `Equal` 或 `Cmp` 比较十进制数：

| 升级前 | 升级后 |
| --- | --- |
| `order.Total == refund.Total` | `order.Total.Equal(refund.Total)` |
| `order.Total != refund.Total` | `!order.Total.Equal(refund.Total)` |

要将金额用作 map 键，可以使用其字符串形式，例如 `totals[order.Total.String()]`。如果小数位数不同，`1.5` 与 `1.50` 的字符串也不同。若希望两者匹配，请先调用 `Round`。

编译器无法检测两个 `any` 值中包含的十进制数之间的比较。此类比较现在会触发 panic，因此需要检查所有比较 `any` 类型值的代码。

**排查要点：** 检查参与比较或用作 map 键的结构体是否包含 `numeric.Decimal` 字段，并搜索 `map[numeric.Decimal]`。

#### 任务链回调需要 `Catch` 方法

如果传给任务链 [`Catch`](queues.md#chain-failures) 的任务没有实现 `Catch` 方法，`Dispatch` 现在会返回错误，整个任务链都不会入队。早期版本仍会派发任务链，但在任务失败时无法执行回调。请为该任务添加以下方法：

```go
func (j NotifyImportFailed) Catch(ctx context.Context, err error) error {
	// Notify the import's owner...
	return nil
}
```

**排查要点：**`queue.NewChain(`后接`.Catch(`。

<a name="v0-7-0-behavioral-changes"></a>
### 行为变更与可选调整

- **静态资源 URL。** 如果设置了 `ASSET_URL`，页面现在会从该地址加载 Vite 构建的静态资源。旧版本在运行时会忽略此变量。部署前请将 `public/build` 上传到[你的 CDN](vite.md#serving-assets-from-a-cdn)，或移除 `ASSET_URL`。
- **布尔值下拉菜单。** 传给 `selected` 的当前值为 `bool` 时，现在只选中布尔值相同的选项。旧版本会在值为 `true` 时选中全部选项，为 `false` 时一个也不选。由于 `"pro"` 不是布尔值，当前值为布尔值时，`selected "plan" "pro" .IsPro` 现在总是返回 `false`。请改用套餐名称作为当前值。单个复选框使用 `checked` 的行为保持不变。
- **交互提示的默认值。** [交互提示](console.md#running-unattended)现在会用 `console.Required` 和 `console.Validate` 检查默认值。如果定时命令或部署命令在无人值守模式下使用了未通过验证的默认值，命令会失败。请在部署前加上 `--no-interaction` 运行一次这些命令。
- **用户不存在。** 自定义的 `Users` 提供者和请求守卫可以直接返回查询错误。Laravel 会把查不到记录视为[用户不存在](authentication.md#stateless-authentication)，因此可以移除其中的 `auth.Found` 调用。若要拒绝已存在的用户，请返回 `auth.ErrUserNotFound`。如果业务代码直接调用提供者，仍需用 `auth.Found` 处理该调用的结果。
- **MySQL 和 MariaDB 死锁。** [死锁](database.md#handling-deadlocks)会导致整个事务回滚。如果代码忽略错误继续执行，后续查询和 `db.Transaction` 现在都会返回死锁错误，避免仅保存死锁之后的写入。可用 `db.TransactionWithAttempts` 重试整个事务。
- **AI 对话中的文件。** 持久化对话现在会保存从存储磁盘或本地路径添加的文件引用，后续对话时会重新读取文件。若应用原本在第一次回复后就删除文件，请改为在[对话](ai.md#attachments-in-stored-conversations)可能继续的期间保留文件。上传的文件仍随消息一起保存。
- **发送给兼容 OpenAI 的服务商的文件。** Laravel 现在会发送 PDF、音频和其他文件。此前除图片外的文件都被静默忽略。非图片文件无法通过 URL 附加，因此 `ai.FromURL` 遇到此类文件会返回错误。请改为附加文件内容。
- **AI 服务商选项。** 和 OpenAI、Anthropic 一样，Gemini 和兼容 OpenAI 的服务商现在也能收到通过 `Option` 设置的选项，旧版本会忽略这些选项。如果智能体可能使用多个服务商，请将专属选项放在对应服务商的名称下，例如 `Option("openai", map[string]any{"store": true})`。
- **网页搜索域名。** OpenAI 和 xAI 现在会遵循 `ai.AllowedDomains` 和 `ai.BlockedDomains`。Gemini 不支持按域名筛选，包含域名筛选条件的请求现在会失败，先前则会搜索所有网站。请从使用 Gemini 的智能体中移除该筛选条件。
- **工具审批中断。** 即使两个请求都批准同一次工具调用，Laravel 也只执行一次。如果服务器在工具执行期间停止，或数据库无法保存结果，Laravel 就无法判断工具是否执行完毕，后续每条新消息都会收到 `409` 响应。要恢复对话，先确认工具是否已执行，再将 `agent_conversations` 中该对话的 `pending_state` 替换为其 `running` 键下的 JSON。如果工具已经执行，请拒绝此次调用。
- **空值搜索筛选条件。** Typesense 无法按 `nil` 筛选，此类查询现在会报错。可以为 `has_author` 等布尔字段建立索引并按它筛选。在 Meilisearch 中，向 `WhereEq` 和 `WhereNe` 传入 `nil` 可以分别查找字段值为空和非空的文档。范围或列表中含有 `nil` 时会报错。
- **工作流恢复。** `workflow:recover` 现在会等到工作流逾期 15 分钟才将其重新入队，避免重复执行仍在繁忙队列中等待的任务。如果清空队列后手动执行该命令，请在 15 分钟后再执行一次。
- **SQS 区域。** 如果环境中设置了 `SQS_REGION`，`sqs` 连接现在优先使用它，覆盖 `AWS_DEFAULT_REGION`。
- **智能体技能。** 新应用已包含更新的智能体技能，其中的认证技能涵盖双因素认证、个人访问令牌和密码确认。升级框架不会自动更新项目仓库中的技能，请让编程助手更新它们：

    ```text
    Update the skills in .agents/skills to match https://github.com/laravel/go/tree/v0.7.0/.agents/skills. Keep any changes and skills we added ourselves, and add any new skills to the Skills section of AGENTS.md.
    ```

---

<a name="v0-6-0"></a>
## v0.6.0

### 不兼容的 API 变更

#### 部分表名和路由参数已变更

Laravel 有新的英语复数和单数构成规则。大多数名称保持不变，但一些模型现在默认从不同的表读取，并且一些[资源路由](routing.md#resource-routes)具有不同的参数名称。你的代码仍然可以编译，因此在部署之前检查这些名称：

| 模型 | 之前的表 | 之后的表 |
| --- | --- | --- |
| `Feedback` | `feedbacks` | `feedback` |
| `Medium` | `mediums` | `media` |
| `Schema` | `schemata` | `schemas` |
| `CameraLens` | `camera_lens` | `camera_lenses` |
| `Travel` | `travels` | `travel` |
| `Energy` | `energy` | `energies` |

| 资源 | 之前的参数 | 之后的参数 |
| --- | --- | --- |
| `caches` | `{cach}` | `{cache}` |
| `media` | `{media}` | `{medium}` |
| `data` | `{datum}` | `{data}` |
| `lenses` | `{lense}` | `{lens}` |

这些是示例，因此请检查你的其他名称不可数或不规则的模型。如果表名称更改，请通过在模型上命名来保留现有表：

```go
func (Feedback) TableName() string {
	return "feedbacks"
}
```

迁移中的`Constrained`方法遵循相同的规则。如果迁移调用`table.ForeignID("feedback_id").Constrained()`，则将表命名为`table.ForeignID("feedback_id").References("feedbacks")`。要保留路由参数的名称，请设置资源的`Parameter`字段。`str.Plural`和`str.Singular`助手也返回新的拼写。

**排查要点：** 检查未定义 `TableName` 方法的模型，并搜索 `.Constrained()`、`route.Resource(`、`str.Plural(` 和 `str.Singular(`。

#### `Middleware.Proxies` 更名为 `TrustedProxies`

如果你在`bootstrap/app.go`中列出了负载均衡器的地址，请重命名该字段。它的值不会改变：

| 升级前 | 升级后 |
| --- | --- |
| `m.Proxies = []string{"10.0.0.0/8"}` | `m.TrustedProxies = []string{"10.0.0.0/8"}` |

你也可以设置新的`m.TrustedHeaders`字段来选择[哪个转发了消息头](middleware.md#trusting-proxies)Laravel 接受这些代理。

**排查要点：** 在 `bootstrap/` 中搜索 `m.Proxies`。

#### Laravel 会拒绝无法调用的可选方法

命令、任务、工作流和广播事件可以定义可选方法，例如`Aliases`、`JobOptions`或`BroadcastAs`。早期版本会忽略其中一些方法，当它们具有错误的签名时，或者当它们具有指针接收器但你按值注册类型时。Laravel 现在返回一个错误，该错误指定了该方法并告诉你如何修复它。命令、任务或工作流会阻止你的应用启动，并且广播事件在你分派它时会失败。

定义`WithTicks`的命令也必须定义`LongRunning`。

要找到这些方法，请运行应用的测试并在测试中分派每个广播事件。

#### `laravel.BuildServices` 原样保存指针

新应用从`services.New`返回`Services`值，并且没有任何变化。如果你的构造函数返回一个指针或接口，Laravel 现在将其存储为返回值，而不是指向它的指针。使用构造函数返回的类型读取它。例如，将`laravel.ServicesOf[**Services](ctx)`更改为`laravel.ServicesOf[*Services](ctx)`。

**排查要点：**`laravel.BuildServices(`和`laravel.ServicesOf[`。

#### 两个结构体不再支持 `==` 比较

`ai.StreamChunk`和`mail.QueuedEmail`现在保存切片，因此将其中两个与`==`进行比较或使用其中一个作为映射键的代码不再编译。相反，比较你需要的字段。

<a name="v0-6-0-behavioral-changes"></a>
### 行为变更与可选调整

- **登录限制。** `auth.Attempt`和`auth.Validate`现在允许每个登录和客户端网络[每分钟五次尝试](authentication.md#throttling-login-attempts)。如果你自己用`rate.Attempt`来计算尝试次数，请删除该代码。如需使用不同的号码，请拨打`auth.AttemptThrottled`。当登录受到限制时，JSON 客户端现在会收到`429`响应而不是`422`。
- **跳过唯一任务。** 调度已经在等待或运行的[唯一任务](queues.md#unique-jobs)，现在返回一个空的`queue.JobID`。如果你存储了 ID，请先检查`""`。
- **MySQL 和 MariaDB 上的更新。** 如果传递到[`Upsert`](queries.md#upserts)的行与除你命名的列之外的唯一索引上的现有行冲突，则更新插入现在会因唯一冲突而失败。早期版本更新了另一行。
- **关联过滤器的限制。** 传递给`HasWhere`、`DoesntHaveWhere`、`HasCountWhere`、`WithRequiredWhere`或`WithCountWhere`的函数中的`Limit`或`Offset`现在适用于每个父级的相关行。早期版本在每个父级上应用一次，因此这些查询可能会返回不同的结果。
- **路由限制。**当某个值不符合路由的`Where`约束时，Laravel 现在会尝试其他路由、公共文件和回退，然后再响应`404`。
- **编码斜杠。**`r.Is`现在将`%2F`视为路径段的一部分，就像路由一样。从 CSRF 保护中排除的路径和为 CORS 允许的路径遵循相同的规则。
- 持续时间为零或负数的**工作流 URL。**`workflow.Expires`现在会创建一个已过期的 URL。早期版本创建了一个永不过期的 URL。要创建没有到期日期的 URL，请忽略该选项。
- **multipart 请求体。** `Limits.Uploads`现在仅在 Laravel 以表单形式读取请求时适用。如果处理函数本身读取 multipart 请求体，则`Limits.Body`适用。
- **数量大。** `big.Int`、`big.Rat`和`big.Float`类型的请求字段最多接受 1,000 个有效数字。
- **繁体中文。**语言为`zh_TW`或`zh_HK`的访问者不再看到`lang/zh.json`的翻译，因为`zh`是简体中文。要为他们翻译你的申请，请添加`lang/zh_Hant.json`。

---

<a name="v0-5-0"></a>
## v0.5.0

<a name="mailables-and-notifications-receive-the-context"></a>
### 邮件和通知接收上下文

可邮寄的`Build`方法和通知的`Messages`方法现在首先采用`context.Context`，因此它们可以[翻译他们的文字](localization.md#queued-jobs-and-emails)并构建 URL。为每一个添加参数：

| 升级前 | 升级后 |
| --- | --- |
| `func (m OrderShipped) Build() mail.Message` | `func (m OrderShipped) Build(ctx context.Context) mail.Message` |
| `func (n InvoicePaid) Messages(user *models.User) (notification.Messages, error)` | `func (n InvoicePaid) Messages(ctx context.Context, user *models.User) (notification.Messages, error)` |

如果测试本身调用`Build`或`Messages`，则通过`client.Context()`。

### `Input.Mismatches` 接收上下文

如果你自己在`validation.Input`上调用`Mismatches`，请传递消息应使用其语言的上下文：`input.Mismatches(ctx)`。

<a name="v0-5-0-behavioral-changes"></a>
### 行为变更与可选调整

- **丢失数据库连接。**如果在查询运行时连接断开，Laravel 将重新连接并再次运行查询。这包括写入，但不包括事务内的查询。如果数据库在连接断开之前提交了写入，则重试可以应用两次。使用唯一索引保护不得重复的写入，例如创建订单。
- **IPv6 速率限制。** 访客限制和登录限制现在将 IPv6 `/64` 网络中的每个地址一起计数。IPv4 限制仍然适用于每个地址。如果你从客户端的 IP 地址构建自己的速率限制密钥，请使用`r.IPNetwork()`获得相同的行为。

---

<a name="v0-4-0"></a>
## v0.4.0

### 关联方法和函数更名

接受查询回调的[关联方法](model-relationships.md#filtering-by-related-models)现在以`Where`结束。重命名这些调用而不更改它们的参数。回调仍然接受相同的构建器，因此你可以保留对预加载的任何顺序和限制。

| 曾用名 | 新名称 |
| --- | --- |
| `WithQuery` | `WithWhere` |
| `WithCountQuery` | `WithCountWhere` |
| `model.LoadQuery` | `model.LoadWhere` |
| `model.LoadManyQuery` | `model.LoadManyWhere` |
| `WhereHas` | `HasWhere` |
| `OrWhereHas` | `OrHasWhere` |
| `WhereDoesntHave` | `DoesntHaveWhere` |
| `OrWhereDoesntHave` | `OrDoesntHaveWhere` |
| `WhereHasCount` | `HasCountWhere` |

保留重定向响应上的`WithQuery`和模型查询上的`WhereDoesntHaveRelation`不变。

如果你已经链接`Has("posts").With("posts")`，则可以将两次调用替换为`WithRequired("posts")`。当两个查询使用相同的过滤器时，`HasWhere("posts", published).WithWhere("posts", published)`变为[`WithRequiredWhere("posts", published)`](model-relationships.md#constraining-eager-loads)。

### 将关联名称移到参数列表末尾

将关联名称移至这些[模型](model-relationships.md#creating-related-models)和[工厂](factories.md#factory-relationships)调用中的最后一个参数。如果只有一种兼容关联与模型类型匹配，则可以省略名称。如果有几个匹配，Laravel 会触发 panic 并列出选择。

| 上次通话 | 显式名称 | 推断名称 |
| --- | --- | --- |
| `model.CreateRelated(r, &post, "comments", &comment)` | `model.CreateRelated(r, &post, &comment, "comments")` | `model.CreateRelated(r, &post, &comment)` |
| `model.CreateManyRelated(r, &post, "comments", comments)` | `model.CreateManyRelated(r, &post, comments, "comments")` | `model.CreateManyRelated(r, &post, comments)` |
| `model.Relate(&post, "comments", &comment)` | `model.Relate(&post, &comment, "comments")` | `model.Relate(&post, &comment)` |
| `model.Associate(&post, "user", &user)` | `model.Associate(&post, &user, "user")` | `model.Associate(&post, &user)` |
| `WhereBelongsTo("user", &user)` | `WhereBelongsTo(&user, "user")` | `WhereBelongsTo(&user)` |
| `OrWhereBelongsTo("user", &user)` | `OrWhereBelongsTo(&user, "user")` | `OrWhereBelongsTo(&user)` |
| `For("user", user)` | `For(user, "user")` | `For(user)` |
| `Has("posts", 3, posts)` | `Has(3, posts, "posts")` | `Has(3, posts)` |
| `HasOne("profile", profiles)` | `HasOne(profiles, "profile")` | `HasOne(profiles)` |
| `HasWith("tags", 2, tags, pinned)` | `HasWith(2, tags, pinned, "tags")` | `HasWith(2, tags, pinned)` |

在接口和显式函数类型中，将名称移至末尾，并将其类型由`string`更改为`...string`。查询构建器的`Has("posts")`没有改变。

<a name="attaching-and-detaching-models"></a>
### 关联与解除关联

当你将模型或指针传递给[连接或分离](model-relationships.md#attaching-and-syncing-join-rows)时，如果只有一个连接表关联匹配，则省略名称。对于 ID、UUID 或多个匹配关联，请使用命名形式：

| 升级前 | 有名字的 | 仅凭模型 |
| --- | --- | --- |
| `model.Attach(r, &post, "tags", tag)` | `model.AttachTo(r, &post, "tags", tag)` | `model.Attach(r, &post, tag)` |
| `model.Detach(r, &post, "tags", tag)` | `model.DetachFrom(r, &post, "tags", tag)` | `model.Detach(r, &post, tag)` |
| `posts.Attach("tags", tags...)` | `posts.AttachTo("tags", tags...)` | `posts.Attach(tags...)` |

即使你的代码可以编译，也要检查带有字符串 ID 的调用。`model.Attach(r, &post, "tags", "abc")`现在将两个字符串视为相关值并在写入之前触发 panic。用`model.AttachTo(r, &post, "tags", "abc")`代替。

如果你已经在开发分支上使用`AttachMissing`，请使用`model.AttachMissing(r, &post, tags...)`或`model.AttachMissingTo(r, &post, "tags", ids...)`。将`model.AttachMissingWith(r, &post, links, "tags")`中的名称移至末尾。

将名称移至`model.AttachWith(r, &post, links, "tags")`、`posts.AttachWith(links, "tags")`、`model.UpdateJoinRow(r, &post, tag.ID, values, "tags")`中的末尾。当映射键或`UpdateJoinRow`的参数是标识一种关联的模型时，你可以省略它。`Sync`、`SyncWith`、`Toggle`仍以名字在前。

### 可省略的列名、关联名和路由参数名

现有的`Latest`、`Oldest`和`FromRoute`调用仍然有效。如果你在接口中声明这些方法或将它们存储在具有显式函数类型的变量中，请将最后的`string`参数更改为`...string`。对于`model.FromRoute`和`model.Related`也同样。

如果 `User` 与 `Post` 之间只有一种关联，可以将 `model.Related[Post](&user, "posts")` 简写为 [`model.Related[Post](&user)`](model-relationships.md#querying-related-models)。若有多个匹配的关联，请保留关联名称。

### 可省略的环境变量默认值

现有的`env.String`、`env.Int`和`env.Bool`调用仍然有效。当你需要`""`、`0`或`false`时，你可以选择[省略后备](configuration.md#reading-environment-variables)。如果你在接口中声明这些方法或使用显式函数类型，请使用后备变量。例如将`String(string, string) string`改为`String(string, ...string) string`。

### 验证方法更名

将`r.ValidateInInto(bag, &form, rules...)`替换为`r.ValidateIntoBag(bag, &form, rules...)`。参数和行为没有改变。

### 请求清理方法更名

将`r.OnFinish(fn)`替换为[`r.AfterResponse(fn)`](context.md#running-work-after-the-response)，以便在刷新 HTTP 响应后运行快速清理。当你需要在发送响应之前或跨命令、任务和计划任务运行的上下文感知完成回调时，请使用[`laravel.OnFinish`](context.md#finish-callbacks)或`laravel.OnFinishFor`。

<a name="v0-4-0-behavioral-changes"></a>
### 行为变更与可选调整

<a name="tracking-loaded-relationships"></a>
#### 嵌入 `model.Model` 跟踪已加载的关联

在`models/`中的每个模型中按值嵌入`model.Model`，包括`models.User`。你一次可以升级一种模型。普通结构保留其以前的行为，并且不需要数据库迁移。

例如添加`go.laravel.com/model`导入，将嵌入字段添加到`models/post.go`。保留现有的列、关联和标签：

```go
package models

import "go.laravel.com/model"

type Post struct {
	model.Model

	ID       int64  `json:"id"`
	EditorID *int64 `json:"editor_id"`
	Editor   *User  `json:"editor,omitzero" model:"belongs_to"`
}
```

如果你按位置构建模型，请在添加嵌入之前切换到命名字段。例如，将`Post{1, nil, nil}`替换为`Post{ID: 1}`。

**排查要点：**`LoadMissing`、`LoadManyMissing`、`Refresh`、`model.Is`以及断言 JSON 或 Inertia 响应中出现哪些关联的测试。

- 如果检查`post.Editor == nil`来决定是否加载编辑器，则使用[`!post.RelationLoaded("editor")`](model-relationships.md#checking-whether-a-relationship-is-loaded)代替。nil`post.Editor`也可以表示查询没有找到编辑器。
- `LoadMissing`和`LoadManyMissing`会跳过返回不匹配的关联，即使在更改外键后也是如此。如果你依赖第二个查询，请改用`Load`或`LoadMany`。`Refresh`现在在重新加载模型时再次查询这些关联。
- 使用`json:"editor,omitzero"`、`web.JSON`和 Inertia 仍然省略卸载的编辑器，但现在在没有编辑器匹配时发送`"editor": null`。更新客户端以接受`null`。Go 的`json.Marshal`仍然省略了两个 nil 值。
- [`model.Is`](models.md#comparing-models)现在比较连接以及主键。如果测试将数据库记录与`Post{ID: 1}`进行比较，请直接比较 ID 或从同一连接获取两个模型。

---

<a name="v0-3-0"></a>
## v0.3.0

### 不兼容的 API 变更

#### CSRF 令牌不匹配时返回 `403` 和 `middleware.ErrCSRFTokenMismatch`

`middleware.ValidateCSRFToken`现在拒绝带有`403 Forbidden`、`middleware.ErrCSRFTokenMismatch`和`X-CSRF-Error: token-mismatch`响应消息头的丢失或不匹配的 CSRF 令牌，而不是非标准的`419 Page Expired`状态代码。内置的`419`“页面过期”原因短语覆盖也已被删除，因为 IETF `draft-ietf-httpbis-pre-denied`将`419`分配给`Purpose Declined`。

**排查要点：** 在 `bootstrap/`、`handlers/` 和 `tests/` 中搜索 `419` 和 `Page Expired`。

如果你在`bootstrap/app.go`中处理过期的 Inertia 表单，请在`Errors.Render`（或`Errors.Respond`）中将`middleware.ErrCSRFTokenMismatch`与`errors.Is`匹配，而不是检查`res.Status == 419`，这样其他`403`响应（例如授权拒绝）就不会被重定向：

```go
func renderError(r *web.Request, err error) *web.Response {
	if errors.Is(err, middleware.ErrCSRFTokenMismatch) && r.Header.Get("X-Inertia") != "" {
		return web.Back().
			WithStatus(http.StatusSeeOther).
			With("status", "The page expired. Please try again.")
	}

	return nil
}
```

检查`status === 419`的前端代码（例如 Inertia`httpException`监听器或`fetch`处理函数）应该检查`X-CSRF-Error`响应头（`headers["x-csrf-error"] === "token-mismatch"`）。

---

#### 维护模式已移除

Laravel 不再有维护模式。`down`、`up`命令、`laravel.IsDownForMaintenance`、`middleware.PreventRequestsDuringMaintenance`已被删除，默认的全局中间件不再在每次请求时读取 down 文件。

部署脚本和 CI 中的**排查要点：**、`IsDownForMaintenance`、`PreventRequestsDuringMaintenance`、`down`或`up`命令。

如果你在自己的中间件堆栈中列出了`middleware.PreventRequestsDuringMaintenance{}`，请删除它，并从部署脚本中删除`down`和`up`。要在部署期间使应用脱机，请改用负载均衡器或托管平台。

---

#### 用户类型需实现 `auth.Authenticatable`

身份认证不再按名称读取你的用户类型的`ID`、`Password`、`RememberToken`、`Email`和`EmailVerifiedAt`字段。你的用户类型将实现`auth.Authenticatable`，如果使用[邮件验证](verification.md)则实现`auth.MustVerifyEmail`。现在，只要身份认证使用户登录，编译器就会检查这些方法，因此缺少这些方法的用户类型会停止构建，而不是在第一次登录时触发 panic。`auth.RequireVerifiedEmail`是例外：当登录用户到达`auth.MustVerifyEmail`时，它会检查它，如果类型缺少它，则会触发 panic。

**排查要点：**传递给`auth.Session`、`auth.ModelUsers`、`laravel.Users`的用户类型，通常是`models.User`。

将这些方法添加到`models/user.go`，并导入`strconv`：

```go
func (u User) AuthIdentifier() string {
	return strconv.FormatInt(u.ID, 10)
}

func (u User) AuthPassword() string {
	return u.Password
}

func (u User) AuthRememberToken() string {
	if u.RememberToken == nil {
		return ""
	}

	return *u.RememberToken
}
```

如果你的应用使用邮件验证，还要在`User`上实施`auth.MustVerifyEmail`：

```go
func (u User) HasVerifiedEmail() bool {
	return u.EmailVerifiedAt != nil
}

func (u User) EmailForVerification() string {
	return u.Email
}
```

保留价值接收者。指针接收器不满足接口。如果你的`Password`是`*string`，就像[社交登录](social-login.md)一样，当它为零时返回`""`。

`AuthIdentifier`必须返回与之前相同的 ID 文本、`ID`字段的`fmt.Sprint`，或者现有会话并记住 cookie 会停止匹配其用户。`strconv.FormatInt`给出`int64`ID 的文本。

Laravel 也不再识别`EmailVerified`布尔字段，或`time.Time`或`sql.NullTime`类型的`EmailVerifiedAt`。无论你的领域是什么，`HasVerifiedEmail`现在就决定了。

### 行为变更与可选调整

- **回退仅处理`GET`和`HEAD`。**对未知路径的任何其他请求，例如发布到不存在的页面的表单，现在会在不运行回退或其中间件的情况下获得`404`，因此它不再从`ValidateCSRFToken`获得`403`。在 API 前缀下，那个`404`就是 JSON。如果后备必须接受其他方法，例如将请求转发到另一个应用的方法，请改为将其注册为`route.Any("/{path...}", ..)`。
- **挂载存储磁盘是常规路由。**`route:list`现在将每个已安装的本地磁盘显示为`GET|HEAD|PUT /storage/{path...}`而不是`ANY`后备。路由名称，例如`storage.public`，不会改变。
- **生成的 ULID 现在为小写。**、`str.ULID`、`factory.Faker.ULID`和自动生成的`db:",ulid"`模型键现在会生成小写 ULID，例如`01arz3ndektsv4rrffq69g5fav`，而不是大写。现有的大写键仍然通过`routing.ULID`和`rule.ULID`，并且当使用存储的大写字符串查询时，它们仍然匹配`model.Find`，`model.FromRoute`和`WhereEq`。更新任何需要大写 ULID 的测试或正则表达式。现有行保持大写，而新行则小写。在 PostgreSQL 和 SQLite 上，文本比较和排序区分大小写，因此小写字母查找与大写字母行不匹配。要使所有键都小写，请运行迁移，将键和引用它们的列都小写，例如`UPDATE posts SET id = lower(id)`和`UPDATE comments SET post_id = lower(post_id)`。如果外键约束检查这些列，请在更新之前将其删除并在更新之后将其添加回来。
- **删除 Web 后备上的 CSRF 解决方法（可选）。**如果你将`.Without(middleware.ValidateCSRFToken{})`添加到`routes/web.go`中的后备中，请将其删除：

```go
// Before
route.Fallback(func(*web.Request) *web.Response {
	return web.Abort(http.StatusNotFound)
}).Without(middleware.ValidateCSRFToken{})

// After
route.Fallback(func(*web.Request) *web.Response {
	return web.Abort(http.StatusNotFound)
})
```

---

<a name="v0-2-0"></a>
## v0.2.0

### 不兼容的 API 变更

#### `auth.Ability` 和 `auth.GuestAbility` 接收 `context.Context`

`go.laravel.com/auth`中的`auth.Ability[U]`和`auth.GuestAbility[U]`现在接收`ctx context.Context`作为它们的第一个参数。`auth.Allows`和`auth.AuthorizeFor`也以`ctx`作为它们的第一个论点。

**排查要点：** `auth.Ability`, `auth.GuestAbility`, `auth.Allows(`, `auth.AuthorizeFor(`.

```go
// Before
func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func DeletePost(ctx context.Context, post *models.Post) auth.Ability[models.User] {
	return func(user *models.User) error {
		commented, err := model.Query[models.Comment]().WhereEq("post_id", post.ID).Exists(ctx)
		if err != nil {
			return err
		}

		return auth.Allow(user.ID == post.UserID && !commented)
	}
}

// Handlers and callers
auth.Authorize(r, policies.DeletePost(r, &post))
auth.AuthorizeFor(&team, policies.CreateProject())
auth.Allows(&team, policies.CreateProject())
```

```go
// After
func UpdatePost(post *models.Post) auth.Ability[models.User] {
	return func(_ context.Context, user *models.User) error {
		return auth.Allow(user.ID == post.UserID)
	}
}

func DeletePost(post *models.Post) auth.Ability[models.User] {
	return func(ctx context.Context, user *models.User) error {
		commented, err := model.Query[models.Comment]().WhereEq("post_id", post.ID).Exists(ctx)
		if err != nil {
			return err
		}

		return auth.Allow(user.ID == post.UserID && !commented)
	}
}

// Handlers and callers
auth.Authorize(r, policies.DeletePost(&post))
auth.AuthorizeFor(r, &team, policies.CreateProject())
auth.Allows(r, &team, policies.CreateProject())
```

更新任何策略包装器（例如`orAdmin`）、测试中的直接能力调用（`policies.UpdatePost(&post)(t.Context(), &user)`）以及`.agents/skills/auth-and-authorization/SKILL.md`中的策略片段。

---

#### `channel.Private` 和 `channel.Presence` 指定用户类型并自动拒绝访客

在`go.laravel.com/routing`、`channel.Private`和`channel.Presence`中现在接受接收经过身份认证的用户指针（`*U`）的回调。在回调运行之前，未经身份认证的访客将被`403 Forbidden`拒绝，因此`user`永远不会是`nil`。

**排查要点：**、`.Private(`、`routes/channels.go`中的`.Presence(`以及任何调用`app.Channels`的扩展包。

```go
// Before
func Channels(channel *routing.Channels) {
	channel.Private("orders.{order}", func(r *web.Request) (bool, error) {
		user := r.User[models.User]()
		if user == nil {
			return false, nil
		}
		order, err := model.FromRoute[models.Order](r, "order")
		if err != nil {
			return false, err
		}

		return order.UserID == user.ID, nil
	})

	channel.Presence("teams.{team}", func(r *web.Request) (*broadcast.Member, error) {
		user := r.User[models.User]()
		if user == nil || strconv.FormatInt(user.TeamID, 10) != r.PathValue("team") {
			return nil, nil
		}

		return &broadcast.Member{ID: strconv.FormatInt(user.ID, 10)}, nil
	})
}
```

```go
// After
func Channels(channel *routing.Channels) {
	channel.Private("orders.{order}", func(r *web.Request, user *models.User) (bool, error) {
		order, err := model.FromRoute[models.Order](r, "order")
		if err != nil {
			return false, err
		}

		return order.UserID == user.ID, nil
	})

	channel.Presence("teams.{team}", func(r *web.Request, user *models.User) (*broadcast.Member, error) {
		if strconv.FormatInt(user.TeamID, 10) != r.PathValue("team") {
			return nil, nil
		}

		return &broadcast.Member{ID: strconv.FormatInt(user.ID, 10)}, nil
	})
}
```

如果通道在没有键入用户模型的情况下进行身份认证（例如，不知道应用用户类型的可重用包或签名令牌），请切换到`channel.PrivateRequest`或`channel.PresenceRequest`，这将保留`func(r *web.Request)`签名并将访客检查留给回调。

---

#### `cache.Use`、`cache.Memo`、`cache.Lock` 和 `cache.RestoreLock` 延迟执行

在`go.laravel.com/cache`中，存储和锁定选择器不再预先采用`ctx`，从而消除了冗余的上下文参数：

- `cache.Named(ctx, name)` → `cache.Use(name)`
- `cache.Memo(ctx)` → `cache.Memo()`
- `cache.Lock(ctx, name, ttl)` → `cache.Lock(name, ttl)`
- `cache.RestoreLock(ctx, name, owner)` → `cache.RestoreLock(name, owner)`
- `cache.RestoreLock(ctx, name, "").ForceRelease(ctx)` → `cache.ForceReleaseLock(ctx, name)`

**排查要点：** `cache.Named(`, `cache.Memo(`, `cache.Lock(`, `cache.RestoreLock(`, `s.UseCache(`.

```go
// Before
reports := cache.Named(r, "database")
total, err := reports.Remember[int](r, "reports:total", time.Hour, countOrders)

theme, ok, err := cache.Memo(r).Get[string](r, "settings:theme")
acquired, err := cache.Lock(r, "reports", 10*time.Second).Run(r, generateReport)
_, err = cache.RestoreLock(ctx, "processing", j.Owner).Release(ctx)
err = cache.RestoreLock(r, "processing", "").ForceRelease(r)
s.UseCache(cache.Named(ctx, "database"))
```

```go
// After
reports := cache.Use("database")
total, err := reports.Remember(r, "reports:total", time.Hour, countOrders)

theme, ok, err := cache.Memo().Get[string](r, "settings:theme")
acquired, err := cache.Lock("reports", 10*time.Second).Run(r, generateReport)
_, err = cache.RestoreLock("processing", j.Owner).Release(ctx)
err = cache.ForceReleaseLock(r, "processing")
s.UseCache(cache.Use("database"))
```

---

#### `storage.Stat` 取代 `Disk.Metadata`，新增顶层函数 `storage.Build`

在`go.laravel.com/storage`中，`Disk.Metadata`已重命名为`Disk.Stat`，并添加了顶级`storage.Stat`和`storage.Build`助手。

**排查要点：** `.Metadata(`, `storage.From(`, `storage.Build`.

```go
// Before
meta, err := storage.From(r).Metadata(r, "reports/monthly.csv")
diskMeta, err := storage.Use("s3").Metadata(r, "reports/monthly.csv")
imports, err := storage.From(ctx).Build(config.LocalDisk{Root: "/var/imports"})
```

```go
// After
meta, err := storage.Stat(r, "reports/monthly.csv")
diskMeta, err := storage.Use("s3").Stat(r, "reports/monthly.csv")
imports, err := storage.Build(ctx, config.LocalDisk{Root: "/var/imports"})
```

---

#### `db.Writer` 返回 `context.Context`

在`go.laravel.com/db`中，`db.Writer(ctx)`现在返回绑定到连接的主要写入器的`context.Context`（匹配`db.Connection`和`db.Outside`）而不是`*db.DB`。

**排查要点：** `db.Writer(`.

```go
// Before
post, err := db.Table("posts").On(db.Writer(r)).Find[models.Post](r, id)
```

```go
// After
post, err := db.Table("posts").Find[models.Post](db.Writer(r), id)
// Also works with models and raw queries:
post, err := model.Find[models.Post](db.Writer(r), id)
```

如果直接需要`*db.DB`写入器句柄，请拨打`db.From(r).Writer()`。

---

#### `redis.From` 返回默认客户端，`redis.Manager` 取代原注册表获取方法

在`go.laravel.com/redis`中，`redis.Default(ctx)`已被删除，`redis.From(ctx)`现在返回默认的`redis.Client`。动态连接注册（`Add`和`Remove`）移至`redis.Manager(ctx)`。

**排查要点：** `redis.Default(`, `redis.From(`.

```go
// Before
views, err := redis.Default(r).Incr(r, "post:42:views").Result()
redis.From(ctx).Add("team:"+team.Slug, config.RedisConnection{URL: team.RedisURL})
err = redis.From(ctx).Remove("team:" + team.Slug)
```

```go
// After
views, err := redis.From(r).Incr(r, "post:42:views").Result()
redis.Manager(ctx).Add("team:"+team.Slug, config.RedisConnection{URL: team.RedisURL})
err = redis.Manager(ctx).Remove("team:" + team.Slug)
```

---

### 行为变更与可选调整

- **粘性数据库连接默认为`true`。** 写入具有只读副本的数据库连接的请求、控制台命令和任务现在会自动从主数据库读取以完成该工作单元的其余部分。如果你的应用有意依赖于非粘性读取，请设置`DB_STICKY=false`（或在命名的`config.Connection`上设置`Sticky: config.NeverSticky`）。
- **可信代理`"*"`仅信任直接调用代理。**`TRUSTED_PROXIES="*"`现在仅信任直接对等点（`RemoteAddr`），而不是`X-Forwarded-For`中的每一跳。如果你的应用位于多个代理后面，请显式配置它们的 IP 或 CIDR。
- **`r.ValidateInto`、`r.ValidateInInto`和`r.QueryInto`上的内联规则（可选）。**你现在可以将`rule.Field(...)`参数直接传递给`r.ValidateInto(&form, rules...)`、`r.ValidateInInto(bag, &form, rules...)`和`r.QueryInto(&q, rules...)`，从而在将处理函数加载的状态传递到验证规则时不再需要具有未导出字段的一次性表单结构。
