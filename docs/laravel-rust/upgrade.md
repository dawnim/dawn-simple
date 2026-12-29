# 版本升级指南

本指南按版本记录 Laravel Rust（`laravel-rust`）中不兼容的 API 变更、默认行为变化以及需要迁移的重点内容。

跨多个版本升级时，请从当前版本的下一版开始，依次完成各版本的升级步骤，直到目标版本。

---

<a name="v0-7-0"></a>
## v0.7.0

### 不兼容的 API 变更

#### `config::app::App` 新增字段

`laravel::config::app::App`现在有一个类型为`Option<String>`的`asset_url`字段。如果你使用列出每个字段的文字构建此结构，请添加`asset_url: None`，或使用`..App::from_env(env)`填充未设置的字段。

**排查要点：** 在 `src/config/` 和 `tests/` 中搜索 `App {`。

---

### 行为变更与可选调整

- **静态资源 URL。** 如果设置了 `ASSET_URL`，页面现在会从该地址加载 Vite 构建的静态资源。旧版本在运行时会忽略此变量。部署前请将 `public/build` 上传到[你的 CDN](templates.md#serving-assets-from-a-cdn)，或移除 `ASSET_URL`。
- **AI 对话中的文件。** 持久化对话现在会保存从存储磁盘或本地路径添加的文件引用，后续对话时会重新读取文件。若应用原本在第一次回复后就删除文件，请改为在[对话](ai.md#conversations)可能继续的期间保留文件。上传的文件仍随消息一起保存。
- **发送给兼容 OpenAI 的服务商的文件。** Laravel 现在会发送 PDF、音频和其他文件。此前除图片外的文件都被静默忽略。非图片文件无法通过 URL 附加，因此 `Attachment::from_url` 遇到此类文件会返回错误。请改为附加文件内容。
- **网络搜索域。**OpenAI 和 xAI 现在遵循你在`web_search()`上允许或阻止的域。Gemini 无法按域过滤，因此包含域过滤器的请求现在会失败，而不是搜索每个站点。从使用 Gemini 的智能体中取出过滤器。
- **空搜索过滤器。**Typesense 无法按`null`进行过滤，因此这些搜索现在会返回错误。索引布尔字段，例如`has_author`，并按其过滤。Meilisearch 仍然支持`is_null`和`is_not_null`，但是当你将范围或列表与`null`进行比较时会返回错误。
- **工作流恢复。** `workflow:recover` 现在会等到工作流逾期 15 分钟才将其重新入队，避免重复执行仍在繁忙队列中等待的任务。如果清空队列后手动执行该命令，请在 15 分钟后再执行一次。
- **SQS 区域。** 如果环境中设置了 `SQS_REGION`，`sqs` 连接现在优先使用它，覆盖 `AWS_DEFAULT_REGION`。
- **智能体技能。** 新应用已包含更新的智能体技能，其中的认证技能涵盖双因素认证、个人访问令牌和密码确认。升级框架不会自动更新项目仓库中的技能，请让编程助手更新它们：

    ```text
    Update the skills in .agents/skills to match https://github.com/laravel/rust/tree/v0.7.0/.agents/skills. Keep any changes and skills we added ourselves, and add any new skills to the Skills section of AGENTS.md.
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

```rust
#[model(table = "feedbacks")]
pub struct Feedback {
    pub id: i64,
    pub message: String,
}
```

迁移中的`constrained`方法遵循相同的规则。如果迁移调用`table.foreign_id("feedback_id").constrained()`，则将表命名为`table.foreign_id("feedback_id").references("feedbacks")`。`plural`和`singular`字符串助手也会返回新的拼写。

**排查要点：** 在 `src/` 和 `database/` 中检查未指定 `table` 选项的 `#[model]` 结构体，并搜索 `.constrained()`、`resource!`、`.plural()` 和 `.singular()`。

#### `isolation_lock_expires_at` 更名为 `isolated_for`

如果某个命令结构体定义了`isolation_lock_expires_at`来选择其[隔离锁](console.md#isolatable-commands)到期的时间，则将该方法重命名为`isolated_for`。它的返回类型没有改变。Laravel 忽略旧名称的方法，因此锁定将在默认一小时后过期。

**排查要点：** 在 `src/` 中搜索 `isolation_lock_expires_at`。

#### `RelationCount` 改为 `RelationAggregate<u64>`

`User::posts.count()`和`count_where`现在返回`laravel::model::RelationAggregate<u64>`而不是`laravel::model::RelationCount`。诸如`User::posts.count().ge(3)`之类的调用不会改变。如果你命名了类型（例如在函数签名中），请将其替换。

**排查要点：** 在 `src/` 中搜索 `RelationCount`。

#### 配置结构体新增字段

列出这些类型的每个字段的结构文字不再编译。添加新字段，或者从`from_env`开始填写未设置的字段，如`..S3Disk::from_env(env)`：

| 类型 | 新领域 |
| --- | --- |
| `laravel::config::filesystems::S3Disk` | `server_side_encryption`, `kms_key_id`, `bucket_key_enabled`, `storage_class` |
| `laravel::config::mail::Mail` | `tries`, `backoff` |
| `laravel::config::ai::Anthropic` | `headers` |
| `laravel::config::cloud::Cloud` | `error_monitoring`, `command_uuid` |

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `S3Disk {`、`Mail {`、`Anthropic {` 和 `Cloud {`。

#### AI SDK 类型新增字段

如果你自己构建或解构这些类型（例如在自定义 AI 提供者中），请添加新字段：

| 类型 | 新领域 | 使用价值 |
| --- | --- | --- |
| `Step`, `StepResponse` | `raw_usage` | `serde_json::Value::Null` |
| `ProviderError` | `usage` | `None` |
| `Event::StreamStart` | `conversation_id` | `None` |

当你匹配`Event::StreamStart`时，你可以用`..`来结束模式。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `StepResponse {`、`Step {`、`ProviderError {` 和 `StreamStart {`。

#### `#[derive(Authenticatable)]` 新增两个名称

现在，派生程序将`token_can`方法添加到你的用户类型中，用于检查[令牌权限范围](api-authentication.md#checking-scopes)。如果你的用户已有具有该名称的方法，请重命名你的方法。

导出还将名为`two_factor`的字段视为用户的[双因素凭证](two-factor-authentication.md#setting-up)。如果你有一个具有该名称的字段用于其他内容，请重命名该字段并保留其列`#[column("two_factor")]`。

**排查要点：** 在 `src/models/` 中搜索 `fn token_can` 和 `two_factor:`。

#### `distinct` 规则需要列表

保存一个值的字段（例如`String`）上的`#[validate(distinct)]`现在是一个编译错误。早期版本编译了它，但每个请求都无法验证。要跨列表项目检查某个字段，请在列表中命名该字段，如`invitees: Vec<Invitee>`中的`#[validate(distinct(email))]`。

**排查要点：** 在 `src/` 中搜索 `#[validate]` 属性中的 `distinct`。

---

### 行为变更与可选调整

- **登录限制。** `attempt`和`validate`现在允许每个登录和客户端网络使用[每分钟五次尝试](authentication.md#throttling-login-attempts)，即使你不调用`throttle`。如果你自己用`rate_limit::attempt`来计算尝试次数，请删除该代码。要允许使用不同的号码，请在尝试时拨打`throttle`。当登录受到限制时，JSON 客户端现在会收到`429`响应而不是`422`。
- **IP 地址列。**在 PostgreSQL 上，`table.ip_address(..)`现在创建`inet`列而不是`varchar(45)`。你现有的列不会改变，并且`IpAddr`字段读取这两种类型。但是，`String`字段无法读取`inet`列，因此它在你从头开始迁移的任何数据库（例如测试数据库）上都会失败。将字段更改为`std::net::IpAddr`，或将迁移更改为`table.string("ip_address").length(45)`。
- **MySQL 和 MariaDB 上的更新。** 如果传递到[`upsert`](queries.md#upserts)的行与除你命名的列之外的唯一索引上的现有行冲突，则更新插入现在会因唯一冲突而失败。早期版本更新了另一行。
- **繁体中文。**语言为`zh_TW`或`zh_HK`的访问者不再看到`lang/zh.json`的翻译，因为`zh`是简体中文。要为他们翻译你的申请，请添加`lang/zh_Hant.json`。

---

<a name="v0-5-0"></a>
## v0.5.0

### 不兼容的 API 变更

#### 派发任务返回 `Option`

现在，等待调度会告诉你 Laravel 是否已将任务排队。当由于另一个调度已经持有其锁而跳过[唯一任务](queues.md#unique-jobs)时，它返回`None`：

| 调用 | 升级前 | 升级后 |
| --- | --- | --- |
| `queue::dispatch(job).await?` | `JobId` | `Option<JobId>` |
| `queue::bulk(jobs).await?` | `Vec<JobId>` | `Vec<Option<JobId>>` |
| `queue::chain(jobs).await?` | `ChainDispatched` | `Option<ChainDispatched>` |

忽略返回值的调用不会改变。如果存储或返回 ID，请处理`None`。不唯一的工作总是返回`Some`。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `JobId`、`ChainDispatched`，并检查用 `let` 绑定 `queue::dispatch`、`queue::bulk` 或 `queue::chain` 返回值的位置。

#### 已移除 `retry_on_lost_connection`

Laravel 现在默认在连接丢失后重试查询，因此`Query::retry_on_lost_connection`不再存在。删除对它的每次调用。

**排查要点：** 在 `src/`、`database/` 和 `tests/` 中搜索 `retry_on_lost_connection`。

#### `config::app::App` 新增 `locale` 和 `fallback_locale` 字段

`laravel::config::app::App`获得`locale`和`fallback_locale`，从`APP_LOCALE`和`APP_FALLBACK_LOCALE`读取。两者均默认为`en`。列出每个字段的结构体文字不再编译。添加两个字段，或用`..App::from_env(env)`填写未设置的字段。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `App {`。

---

### 行为变更与可选调整

- **丢失数据库连接。**如果在查询运行时连接断开，Laravel 将重新连接并再次运行查询。这包括写入，但不包括事务内的游标或查询。如果数据库在连接断开之前提交了写入，则重试可以应用两次。使用唯一索引保护不得重复的写入，例如创建订单。
- **IPv6 速率限制。** 访客限制和登录限制现在将 IPv6 `/64` 网络中的每个地址一起计数。IPv4 限制仍然适用于每个地址。如果你从`request.ip()`构建自己的速率限制键，请使用`request.ip_network()`获得相同的行为。

---

<a name="v0-4-0"></a>
## v0.4.0

### 不兼容的 API 变更

#### 验证规则接收选项数组

在`#[validate]`属性中，将`one_of`、`not_one_of`、`contains`和`doesnt_contain`的值括在括号中。例如，将`one_of("draft", "published")`更改为`one_of(["draft", "published"])`，将`contains("editor")`更改为`contains(["editor"])`。

[条件规则](validation.md#conditional-rules)现在匹配 Rust 数组、向量或切片中的任何值。如果你使用`required_if(ids, [1, 2])`来比较整个数组，请改用`required_if(ids, json!([1, 2]))`。

#### 模型新增 `load_where` 方法

如果`#[model]`结构体定义了名为`load_where`的字段或方法，请将其重命名以避免与新的[关联加载器](model-relationships.md#loading-into-models-you-already-have)冲突。对于名为`load_where`的数据库列，将`#[column("load_where")]`添加到重命名的字段中。你不需要重命名该列。

#### `laravel::str::Ulid` 成为独立的全小写类型

`laravel::str::Ulid`不再再出口`ulid`箱子的`Ulid`。它以小写形式显示、序列化和存储，就像 Laravel 的 ULID 一样，并且它解析任一情况。除了`timestamp_ms()`之外，它没有自己的方法：

| 升级前 | 升级后 |
| --- | --- |
| `Ulid::new()` | `laravel::str::ulid()` |
| `ulid.to_string()`或`ulid.to_str(&mut buf)`，大写 | `ulid.to_string()`，小写 |
| 任何其他`ulid`的箱子方法，例如`ulid.increment()`或`Ulid::with_source(&mut rng)` | 用`ulid::Ulid::from(id)`和`Ulid::from(value)`转换，用`ulid`3 |

**排查要点：** 在 `src/`、`database/` 和 `tests/` 中搜索 `Ulid::new(`、`.to_str(`、`.increment()`、`with_source` 和 `ulid::Ulid`。在 `Cargo.toml` 中搜索 `ulid =`。

只有`laravel::str::Ulid`实现`ModelKey`并与数据库值相互转换。由`ulid::Ulid`键入的模型应使用`laravel::str::Ulid`代替。

早期版本存储的键是大写的，`Ulid`现在是小写的。在 PostgreSQL 和 SQLite 上，按大小写比较文本，`find`、路由模型绑定和这些列上的`where`子句不再与大写行匹配。将迁移中存储的值（键和引用它们的列）小写，例如`UPDATE posts SET id = lower(id)`和`UPDATE comments SET post_id = lower(post_id)`。如果外键约束检查这些列，请在更新之前将其删除并在更新之后将其添加回来。MySQL 的默认排序规则忽略大小写，因此其中的行仍然匹配。

#### `TypesenseEngine` 新增 `embedding_api_key` 字段

`laravel::config::search::TypesenseEngine`获得`embedding_api_key`，从`TYPESENSE_EMBEDDING_API_KEY`读取。列出每个字段的结构体文字不再编译。添加`embedding_api_key: None`，或者将未设置的字段填写为`..TypesenseEngine::from_env(env)`。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `TypesenseEngine {`。

#### 限定作用域的路由绑定需要关联

当子参数使用自定义键（例如`/users/{user}/blog/{post:slug}`）或当路由或组调用`scope_bindings`时，[嵌套模型](models.md#nested-models)的范围仅限于其父级。当处理函数绑定两个模型并且没有关联连接它们时，早期版本会查找子模型而不查找其父模型。Laravel 现在响应`500`错误，该错误指定了两个模型。由于路由仍然可以编译，因此仅当请求命中路由时才会出现错误。当绑定模型没有关联时，作用域广播通道会失败，并返回`500`；而当绑定为作用域子项时，手写的`RouteModel`实现会失败，返回`500`。

如果子模型属于父模型，则在他们之间添加[关联](model-relationships.md)。如果两个车型不相关，比如`/groups/{group}/periods/{period:number}`共用一段时间，则在路由或团体上拨打`without_scoped_bindings`：

```rust
route
    .put("/groups/{group}/periods/{period:number}", groups::periods::update)
    .without_scoped_bindings();
```

**排查要点：** 在 `src/` 中查找将 `{child:key}` 参数嵌套在另一个参数下的路由路径，并搜索 `scope_bindings` 和 `impl RouteModel`。

#### `RequestGuard::user` 接收 `&mut Request`

`laravel::auth::RequestGuard::user`现在采用`request: &mut Request`而不是`request: &Request`，因此认证守卫可以将经过验证的凭据（例如令牌权限范围）附加到`request.extensions_mut()`。更新你的`RequestGuard`实施以接受`&mut Request`。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `impl RequestGuard for`。

#### `S3Disk` 新增 `prefix`、`connect_timeout` 和 `timeout` 字段

`laravel::config::filesystems::S3Disk`获得`prefix`、`connect_timeout`、`timeout`。`S3Disk::from_env`从`AWS_PREFIX`读出`prefix`。列出每个字段的结构体文字不再编译。添加`prefix: String::new()`、`connect_timeout: None`、`timeout: None`，或者将未设置的字段填写为`..S3Disk::from_env(env)`或`..S3Disk::new(bucket, region)`。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `S3Disk {`。

---

### 行为变更与可选调整

- **记住账号。**Laravel 现在检查每个“记住我”cookie 中的过期日期。早期版本的 Cookie 内容没有过期日期，因此选择“记住我”的用户在会话过期时需要重新登录。

---

<a name="v0-3-0"></a>
## v0.3.0

### 不兼容的 API 变更

#### CSRF 令牌不匹配时返回 `403` 和 `TokenMismatch`

`PreventRequestForgery`现在拒绝带有`403 Forbidden`、`laravel::http::middleware::TokenMismatch`错误和`X-CSRF-Error: token-mismatch`响应消息头（而不是非标准`419 Page Expired`状态代码）丢失或不匹配的 CSRF 令牌。内置的`419 => "Page Expired"`原因短语覆盖也已被删除，因为 IETF`draft-ietf-httpbis-pre-denied`将`419`分配给`Purpose Declined`。

**排查要点：** 在 `src/` 和 `tests/` 中搜索 `419` 和 `Page Expired`。

如果你在`src/app.rs`中处理过期的 Inertia 表单，请匹配`errors.render`中的`TokenMismatch`（或`errors.respond`中的`error.is::<TokenMismatch>()`）而不是检查`response.status() == 419`，这样其他`403`响应（例如授权拒绝）就不会被重定向：

```rust
use laravel::http::middleware::TokenMismatch;
use laravel::prelude::*;

Application::configure()
    .with_errors(|errors, _| {
        errors.render(|_: &TokenMismatch, request, _| {
            if request.header("X-Inertia").is_some() {
                return Some(
                    Redirect::back()
                        .status(303)
                        .with("status", "The page expired. Please try again."),
                );
            }

            None
        });
    })
```

检查`status === 419`的前端代码（例如 Inertia`httpException`监听器或`fetch`处理函数）应该检查`X-CSRF-Error`响应头（`headers["x-csrf-error"] === "token-mismatch"`）。

#### 统一数据库 API 并移除 `laravel::db::sqlx`

Laravel 用自己的内部驱动层取代了`tokio-postgres`、`mysql_async`和`rusqlite`上的`sqlx`。双`Any*`和通用`Connection<DB>`API 已折叠为`laravel::db`下的一组具体类型，并且`laravel::db::sqlx`和`laravel::db::Backend`已被删除。

**排查要点：** 在 `src/`、`database/` 和 `tests/` 中搜索 `AnyConnection`、`AnyTransaction`、`AnyQuery`、`AnyRow`、`AnyQueryResult`、`AnyResultSet`、`connection_for`、`default_connection_for`、`db::sqlx`、`sqlx::`、`PgConnectOptions`、`MySqlConnectOptions`、`SqliteConnectOptions` 和 `Backend`。

| 升级前 | 升级后 |
| --- | --- |
| `laravel::db::AnyConnection` | `laravel::db::Connection` |
| `laravel::db::AnyTransaction<'_>` | `laravel::db::Transaction<'_>` |
| `laravel::db::AnyQuery<'_>` | `laravel::db::Query<'_>` |
| `laravel::db::AnyRow` | `laravel::db::Row` |
| `laravel::db::AnyQueryResult` | `laravel::db::QueryResult` |
| `laravel::db::AnyResultSet` | `laravel::db::ResultSet` |
| `laravel::db::connection_for::<DB>(name)` | `laravel::db::connection(name)` |
| `laravel::db::default_connection_for::<DB>()` | `laravel::db::default_connection()` |
| `laravel::db::sqlx::AssertSqlSafe` | `laravel::db::AssertSqlSafe` |
| `laravel::db::sqlx::Error` | `laravel::db::DatabaseError` |
| `sqlx::postgres::PgConnectOptions` | `laravel::config::database::PostgresOptions` |
| `sqlx::mysql::MySqlConnectOptions` | `laravel::config::database::MySqlOptions` |
| `sqlx::sqlite::SqliteConnectOptions` | `laravel::config::database::SqliteOptions` |

将`database/migrations/`中的迁移签名更新为`&mut Transaction<'_>`或`&Connection`：

```rust
// Before (database/migrations/0001_01_01_000000_create_users_table.rs)
use laravel::db::AnyTransaction;

pub async fn migrate(tx: &mut AnyTransaction<'_>) -> laravel::Result<()> {
    tx.schema().create("users", |table| {
        table.id();
        table.string("email").unique();
    }).await?;

    Ok(())
}
```

```rust
// After (database/migrations/0001_01_01_000000_create_users_table.rs)
use laravel::db::Transaction;

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    tx.schema().create("users", |table| {
        table.id();
        table.string("email").unique();
    }).await?;

    Ok(())
}
```

替换应用代码、仓库和手册`FromRow`或`Decode`实现中的`connection_for`、`default_connection_for`、`AnyConnection`、`AnyRow`和`sqlx::AssertSqlSafe`：

```rust
// Before
use laravel::db::{self, AnyRow, FromRow};
use laravel::db::sqlx::AssertSqlSafe;

let connection = db::default_connection_for::<db::sqlx::Postgres>()?;

let rows: Vec<AnyRow> = connection
    .query(AssertSqlSafe(format!("SELECT id FROM {table}")))
    .select()
    .await?;

impl FromRow for Summary {
    fn from_row(row: &AnyRow) -> laravel::Result<Self> {
        Ok(Self { id: row.try_get("id")? })
    }
}
```

```rust
// After
use laravel::db::{self, AssertSqlSafe, FromRow, Row};

let connection = db::default_connection()?;

let rows: Vec<Row> = connection
    .query(AssertSqlSafe(format!("SELECT id FROM {table}")))
    .select()
    .await?;

impl FromRow for Summary {
    fn from_row(row: &Row) -> laravel::Result<Self> {
        Ok(Self { id: row.try_get("id")? })
    }
}
```

将`sqlx::Error`向下转换为`laravel::db::DatabaseError`和`as_server_error()`（或使用辅助函数`db::is_unique_violation`，`db::is_foreign_key_violation`，`db::is_check_violation`和`db::is_lost_connection`）：

```rust
// Before
if let Some(error) = err.downcast_ref::<laravel::db::sqlx::Error>() {
    if let Some(db_error) = error.as_database_error() {
        let code = db_error.code();
    }
}
```

```rust
// After
if let Some(error) = err.downcast_ref::<laravel::db::DatabaseError>() {
    if let Some(server) = error.as_server_error() {
        let code = server.code.as_deref();
    }
}
```

如果你的应用通过`ConnectionConfig::postgres`、`ConnectionConfig::mysql`、`ConnectionConfig::mariadb`或`ConnectionConfig::sqlite`以编程方式配置连接，请在`laravel::config::database`中从`sqlx`的连接选项切换到 Laravel 的选项类型：

```rust
// Before
use laravel::config::database::ConnectionConfig;
use laravel::db::sqlx::postgres::{PgConnectOptions, PgSslMode};

let config = ConnectionConfig::postgres(
    PgConnectOptions::new()
        .host("db.internal")
        .database("app")
        .ssl_mode(PgSslMode::VerifyFull),
);
```

```rust
// After
use laravel::config::database::{ConnectionConfig, PostgresOptions, SslMode};

let config = ConnectionConfig::postgres(
    PostgresOptions::new()
        .host("db.internal")
        .database("app")
        .ssl_mode(SslMode::VerifyFull),
);
```

基于 URL 的配置（`DATABASE_URL`和`ConnectionConfig::url(...)`）没有改变。如果你的`Cargo.toml`导入`sqlx`只是为了命名 Laravel 重新导出的类型，请删除该依赖关联。

---

### 行为变更与可选调整

- **PostgreSQL 类型感知语句缓存、查询计划和本机枚举。**连接保留 PostgreSQL 的默认`plan_cache_mode`（`auto`），按 SQL 文本和参数类型缓存准备好的语句，并在 DDL 使缓存计划无效（`0A000`或`26000`）时在事务外重试一次。如果应用需要在每次执行倾斜列或部分索引时自定义查询计划，请在连接上配置`.initialize("SET plan_cache_mode = 'force_custom_plan'")`。将`statement_cache_capacity=0`添加到连接 URL（或在`PostgresOptions`上调用`.statement_cache_capacity(0)`）对事务模式池化器（例如 PgBouncer）使用未命名语句。本机 PostgreSQL`ENUM`列从 Rust 字符串和`#[derive(Enum)]`值绑定和光标分页，无需手动转换。由于字符串、`Ulid`、JSON 和`Vector`绑定让 PostgreSQL 从上下文中推断出它们的 SQL 类型，因此没有为这些参数提供类型提示的原始 SQL 表达式（例如`concat('%', $1, '%')`或`($1 IS NULL OR status = $2)`）需要像`$1::text`这样的显式转换。
- **回退仅处理`GET`和`HEAD`。** 对未知 URI 的任何其他请求，例如发布到不存在的页面的表单，现在会在不运行回退或其中间件的情况下获得`404`，因此它不再从`PreventRequestForgery`获得`403`。如果后备必须接受其他方法，例如将请求转发到另一个应用的方法，请改为将其注册为`route.any("/{*path}", ..)`。
- **Laravel 用 JSON `404`回答未知的 API URI。**当你的应用注册 API 路由时，Laravel 会在 API 前缀下注册后备，因此对诸如`/api/missing`之类的 URI 的请求会在不启动会话的情况下获得`{"message":"Not Found"}`。`src/routes/api.rs`中的后备仍然占据其位置。`route:list`现在列出`/api/{fallback}`。
- **服务器在 75 秒后关闭空闲连接。** 75 秒内未发送请求的连接现已关闭，而活动请求、事件流和升级连接（例如 WebSocket）保持打开状态。如果反向代理或负载均衡器位于`serve`之前，请将`SERVER_IDLE_TIMEOUT`保持在代理的上游空闲超时之上，或将其设置为`0`以保持空闲连接打开。
- **API 路由用 JSON`405`回答错误的方法。**诸如`POST /api/version`之类的针对`GET`路由的请求现在得到`{"message":"Method Not Allowed"}`而不是 HTML 页面。
- **删除后备解决方法（可选）。**从`src/routes/web.rs`的后备中删除`.without_middleware::<PreventRequestForgery>()`，从`src/routes/api.rs`中删除`route.fallback(async || laravel::abort(404))`：

```rust
// Before
route
    .fallback(async || laravel::abort(404))
    .without_middleware::<PreventRequestForgery>();

// After
route.fallback(async || laravel::abort(404));
```

---

<a name="v0-2-0"></a>
## v0.2.0

### 不兼容的 API 变更

#### 在模块级别声明 `laravel::db::migrations!`

`laravel::db::migrations!`已从表达式位置宏（`laravel::db::migrations!("database/migrations")`）移动到定义返回`Migrations`的函数的模块级声明（`laravel::db::migrations!(fn migrations = "database/migrations");`）。将生成的迁移模块移出函数体可以让`rust-analyzer`索引你的迁移文件以完成、悬停、转到定义和内联诊断，而不会出现`E0583`路径错误。

**排查要点：** 在 `src/` 中搜索 `migrations!(`，尤其要检查 `src/app.rs`、实现 `ServiceProvider::register` 的服务提供者以及自定义测试辅助函数。

```rust
// Before (src/app.rs)
pub fn configure() -> ApplicationBuilder {
    Application::configure()
        .with_migrations(laravel::db::migrations!("database/migrations"))
        .with_schema(laravel::db::schema!("database/schema"))
        // ...
}
```

```rust
// After (src/app.rs)
laravel::db::migrations!(fn migrations = "database/migrations");

pub fn configure() -> ApplicationBuilder {
    Application::configure()
        .with_migrations(migrations())
        .with_schema(laravel::db::schema!("database/schema"))
        // ...
}
```

以相同的方式更新注册包或模块迁移的服务提供者：

```rust
// Before (service provider)
impl ServiceProvider for BillingServiceProvider {
    fn register(&self, app: &mut Registrar) {
        app.migrations().add(laravel::db::migrations!("database/migrations"));
    }
}
```

```rust
// After (service provider)
laravel::db::migrations!(fn migrations = "database/migrations");

impl ServiceProvider for BillingServiceProvider {
    fn register(&self, app: &mut Registrar) {
        app.migrations().add(migrations());
    }
}
```

如果需要从其他模块调用生成的函数，可以添加可见性修饰符（`pub fn migrations = "..."`或`pub(crate) fn migrations = "..."`）。`laravel::db::schema!("database/schema")`没有改变。

---

### 行为变更与可选调整

- **粘性数据库连接默认为`true`。** 写入具有只读副本的数据库连接的请求、控制台命令和排队任务现在会自动从写入器读取该工作单元的剩余部分。`first_or_create`和`update_or_create`还将它们的初始查找固定到写入连接。如果你的应用有意依赖于非粘性读取，则设置`DB_STICKY=false`（或在`ConnectionConfig`上调用`.sticky(false)`）。
- **零`Decimal`值在显示或序列化时保留其比例。** 带有正刻度的保持零的`Decimal`（例如保持`0.00`的`DECIMAL(10, 2)`列）现在格式化并序列化为`"0.00"`而不是`"0"`。标度为`0`的零值仍格式为`"0"`。检查断言字符串化零小数的任何测试或 JSON 快照。
- **JSON 关键字节预算以`LimitBody`缩放。**对于 JSON 请求体，所有键（每个键都以其父前缀计算）的累积长度现在上限为路由`LimitBody`的十倍（默认 2MB 限制为 20MB；`LimitBody::none()`下不上限），超过时返回`413 Content Too Large`。验证错误载荷的累积错误字节数也上限为 256 KB，同时还有 1,000 个字段的限制（始终至少保留第一个错误）。
- **数据库队列`jobs`表索引更改为`(queue, id)`（可选）。**`laravel::queue::tables!()`现在在`("queue", "id")`上创建复合索引，而不是在`"queue"`上创建单列索引，以实现更快的有序 PostgreSQL 队列轮询。使用数据库队列驱动的现有 PostgreSQL 应用可能会添加新的迁移索引`jobs (queue, id)`。
