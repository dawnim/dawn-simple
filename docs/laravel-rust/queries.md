# 查询构造器

- [简介](#introduction)
- [运行查询](#running-queries)
    - [检索行](#retrieving-rows)
    - [聚合值](#aggregates)
    - [分块和流式传输](#chunking-and-streaming)
- [选择语句](#select-statements)
- [条件](#conditions)
    - [比较列和值](#comparing-columns-and-values)
    - [组合条件](#combining-conditions)
    - [列表和范围](#lists-and-ranges)
    - [子查询与 EXISTS](#subqueries-and-exists)
    - [JSON 列](#json-columns)
    - [日期](#dates)
    - [全文检索](#full-text-search)
    - [向量相似度](#vector-similarity)
- [排序、分组、限制和偏移](#ordering-grouping-limit-and-offset)
- [条件子句](#conditional-clauses)
- [加入](#joins)
- [UNION 联合查询](#unions)
- [原始表达式](#raw-expressions)
    - [捕获表达式](#capturing-expressions)
- [插入记录](#inserts)
    - [更新插入](#upserts)
- [更新](#updates)
    - [更新或插入](#update-or-insert)
    - [根据其他数据源更新](#updating-from-another-source)
- [删除](#deletes)
- [连接与事务](#connections-and-transactions)
    - [悲观锁](#pessimistic-locking)
- [调试](#debugging)

<a name="introduction"></a>
## 简介

数据库操作大多是读写数据行，例如列出近期帖子、统计订单或归档不再活跃的记录。查询构造器让你用Rust以链式写法构建查询，并将结果解码为指定类型。

Laravel 为您的活动数据库驱动程序生成 SQL，将所有值绑定为参数，并使用与[原始查询](database.md#raw-queries)相同的连接、只读副本和事务跨 PostgreSQL、MySQL、MariaDB 和 SQLite 运行查询。因为[模型](models.md)建立在查询构建器上，所以此页面上的读取、更新和删除也适用于模型查询。

您可以使用`db::table`开始查询表。它返回一个链式查询构建器，允许您在使用`get`检索结果之前将约束链接到查询上。例如，此处理函数列出了十个最近的活跃用户：

```rust
use laravel::db::{self, col};
use laravel::prelude::*;
use serde::Serialize;

#[derive(db::FromRow, Serialize)]
struct User {
    id: i64,
    name: String,
    email: String,
}

pub async fn index() -> laravel::Result<Json<Vec<User>>> {
    let users: Vec<User> = db::table("users")
        .filter(col("active").eq(true) & col("votes").gt(100))
        .order_by(col("created_at").desc())
        .limit(10)
        .get()
        .await?;

    Ok(Json(users))
}
```

查询是一个普通的Rust值。您可以存储它，从函数返回它，然后克隆它。在等待`get`、`count`或`update`等方法之前，没有任何内容到达数据库，并且运行查询只是借用它，因此一个查询可以计算行数，然后获取它们：

```rust
let active = db::table("users").filter(col("active").eq(true));

let total = active.count().await?;
let users: Vec<User> = active.order_by("id").limit(20).get().await?;
```

<a name="running-queries"></a>
## 运行查询

<a name="retrieving-rows"></a>
### 检索行

`get`将每一行映射到[`db::FromRow`](database.md#mapping-rows-to-structs)，因此查询在选择一列时返回结构体或单个值：

| 方法 | 退货 |
| --- | --- |
| `get::<T>()` | 每一行，如`Vec<T>` |
| `first::<T>()` | 第一行，或`None` |
| `first_or_fail::<T>()` | 第一行，如果没有行匹配则为`404` |
| `find::<T>(id)` | `id`列等于`id`或`None`的行 |
| `find_or_fail::<T>(id)` | 具有给定`id`的行，如果没有行匹配则为`404` |
| `sole::<T>()` | 唯一匹配的行。当没有行匹配时失败，返回`404`；当有多个行匹配时，失败返回`500` |
| `value::<T>(column)` | 第一行一列，或`None` |
| `pluck::<T>(column)` | 每行一列，如`Vec<T>` |
| `exists()` | 是否有行匹配 |

使用类型注释或 turbofish（`first::<User>()`）指定行类型：

```rust
let user: Option<User> = db::table("users").find(42).await?;

let email: Option<String> = db::table("users")
    .filter(col("name").eq("Taylor"))
    .value("email")
    .await?;

let titles: Vec<String> = db::table("posts")
    .filter(col("featured").eq(true))
    .pluck("title")
    .await?;
```

如果页面需要某一行，则使用`find_or_fail`按 ID 查找。当行缺失时，Laravel 返回`404`响应：

```rust
pub async fn show(Params(id): Params<i64>) -> laravel::Result<Json<User>> {
    let user: User = db::table("users").find_or_fail(id).await?;

    Ok(Json(user))
}
```

要在没有行与另一个条件匹配时返回`404`，请使用`first_or_fail`：

```rust
let user: User = db::table("users")
    .filter(col("email").eq("taylor@laravel.com"))
    .first_or_fail()
    .await?;
```

您还可以将行解码为元组，按顺序匹配选定的列。例如，您可以选择两列成对并将它们收集到`HashMap`中：

```rust
use std::collections::HashMap;

let titles: HashMap<String, String> = db::table("roles")
    .select(["name", "title"])
    .get::<(String, String)>()
    .await?
    .into_iter()
    .collect();
```

<a name="aggregates"></a>
### 聚合值

`count`返回`u64`，`avg`返回`Option<f64>`。 `min`、`max`和`sum`对于列的解码类型是通用的，并返回`Option<T>`（对于任何实现[`db::Decode`](database.md#mapping-rows-to-structs)的类型），当没有行匹配时返回`None`：

```rust
use laravel::numeric::Decimal;

let users: u64 = db::table("users").count().await?;

let highest: Option<i64> = db::table("users").max("votes").await?;

let revenue: Option<Decimal> = db::table("orders")
    .filter(col("status").eq("paid"))
    .sum("total")
    .await?;

let rating: Option<f64> = db::table("reviews").avg("stars").await?;
```

整数`sum`解码为`i64`或`Decimal`，小数之和解码为`Decimal`。要计算不同值，请选择`col("user_id").count_distinct()`。

<a name="chunking-and-streaming"></a>
### 分块和流式传输

当你需要处理数千行时，你不希望它们同时全部存储在内存中。`chunk_by_id`返回按唯一的非空键（例如整数、UUID、ULID 或字符串）排序的行页流。每个页面在前一页的最后一个键之后开始，因此循环可能会更新或删除它读取的行：

```rust
use laravel::db::{self, col, values};
use laravel::stream::TryStreamExt;

let mut pages = db::table("users")
    .filter(col("active").eq(false))
    .chunk_by_id::<User>(100, "id");

while let Some(users) = pages.try_next().await? {
    let ids: Vec<i64> = users.iter().map(|user| user.id).collect();

    db::table("users")
        .filter(col("id").is_in(&ids))
        .update(values! { archived: true })
        .await?;
}
```

查询必须选择键列。要从最高调到最低调迭代，请传递`col("id").desc()`而不是`"id"`。 `lazy_by_id`采用相同的参数并一次生成一行，同时仍然一次查询一页：

```rust
let mut newest_first = db::table("users").lazy_by_id::<User>(500, col("id").desc());

while let Some(user) = newest_first.try_next().await? {
    println!("{}: {}", user.id, user.name);
}
```

`chunk(size)`页用限制和偏移代替，因此查询需要`order_by`。仅当循环不更改匹配的行时才使用它。 `cursor`流式传输一个查询的每一行并保持其连接直到流结束。

<a name="select-statements"></a>
## 选择语句

您可能并不总是想从数据库表中选择每一列。使用`select`指定所需的列（包括可选的`as`别名），使用`add_select`将更多列附加到现有的 select 子句，使用`distinct`仅返回唯一的行：

```rust
let users = db::table("users")
    .select(["id", "users.name as author"])
    .add_select(["email"])
    .distinct();
```

数组保存一种类型的项目。要混合名称和表达式，请传递一个元组：

```rust
let totals = db::table("orders")
    .select(("user_id", col("total").sum().alias("lifetime_total")))
    .group_by(["user_id"]);
```

> [!WARNING]
> 尽管 Laravel 引用每个表和列名以防止 SQL 注入，但将不受信任的请求输入作为列名传递仍然会暴露用户不应读取或排序的列。在将用户提供的列名传递给查询之前，始终根据显式允许列表验证用户提供的列名。

<a name="conditions"></a>
## 条件

<a name="comparing-columns-and-values"></a>
### 比较列和值

`filter`限制查询符合条件的行。使用`col`和比较法构建条件：

```rust
db::table("users").filter(col("votes").ge(100));
```

| 方法 | SQL |
| --- | --- |
| `eq`, `ne` | `=`, `<>` |
| `lt`, `le`, `gt`, `ge` | `<`, `<=`, `>`, `>=` |
| `like` | PostgreSQL 上的`like`或`ilike` |
| `starts_with`, `ends_with`, `contains` | `like`与`%`、`_`自动转义 |
| `like_case_sensitive` | SQLite 上的`like`或`glob` |
| `is_in`, `is_not_in` | `in (...)`, `not in (...)` |
| `is_null`, `is_not_null` | `is null`, `is not null` |
| `between` | `between ... and ...` |

比较的参数是一个值，因此字符串有一个绑定参数。要比较两列，请将另一列也包含在`col`中：

```rust
db::table("posts").filter(col("updated_at").gt(col("created_at")));
```

`like`匹配一个模式，忽略大小写，每个数据库的默认设置。对于与用户输入匹配的文字前缀、后缀或子字符串，请使用`starts_with`、`ends_with`或`contains`，它们会自动转义`%`、`_`和`\`。

当大小写重要时（例如优惠券代码），请使用`like_case_sensitive`。无论列的排序规则如何，它都会在每个数据库上区分`SUMMER25`和`summer25`：

```rust
db::table("coupons").filter(col("code").like_case_sensitive("SUMMER%"));
```

在 SQLite 上，其模式必须是一个值（如字符串）而不是另一列。

`is_null`和`is_not_null`检查`NULL`和`NOT NULL`。与`None`（例如`Option`字段）相比，也写`is null`：

```rust
db::table("users").filter(col("email_verified_at").is_not_null());
```

在 SQL 中，`col("team_id").ne(2)`会忽略`team_id`为`NULL`的行。当您想要包含这些行时，请使用`is_distinct_from`，它将`NULL`视为其自己的值：

```rust
let team_id: Option<i64> = Some(2);

db::table("users").filter(col("team_id").is_distinct_from(team_id));
```

对于数据库特定或没有专用方法的自定义运算符，例如 PostgreSQL 的正则表达式运算符（`~*`），将[`db::raw!`](#raw-expressions)条件传递给`filter`：

```rust
db::table("users").filter(db::raw!("email ~* {pattern}"));
```

<a name="combining-conditions"></a>
### 组合条件

将条件组合为`and`为`&`、`or`为`|`、`not`为`!`。运算符优先级与 SQL 匹配，因此`a & b | c`的计算结果为`(a and b) or c`，并且您可以将子表达式括在括号中以明确对条件进行分组：

```rust
use laravel::time::Timestamp;

let since: Timestamp = "2026-10-01T00:00:00Z".parse()?;

let posts = db::table("posts")
    .filter(col("published").eq(true))
    .filter(
        col("status").eq("featured")
            | (col("votes").ge(50) & col("created_at").gt(since)),
    );
```

```sql
select * from "posts"
where "published" = $1
  and ("status" = $2 or ("votes" >= $3 and "created_at" > $4))
```

多个`filter`调用与`and`组合在一起，并且每个调用在生成的 SQL 中都用自己的括号括起来。因为每个调用都是以这种方式隔离的，所以一个`filter`调用中的`or`（`|`）永远不会绕过另一个`filter`调用添加的约束。

条件是一个值，因此你可以命名它，将其传递给函数，然后在循环中构建它。要匹配列表中的任何条件，请使用`db::any`。要匹配每个条件，请使用`db::all`。

在搜索表单上，你通常希望跳过用户留空的字段。仅当你提供值时，`eq_if_some`和`contains_if_some`才适用`eq`和`contains`。对于`None`，它们返回`None`，`filter`会跳过。

例如，该处理函数从[查询字符串](requests.md#query-string-input)读取其过滤器。对`/users?role=admin&name=Taylor`的请求会查找姓名包含“Taylor”的管理员。如果你同时提供姓名和邮箱地址，`db::any_present`会将这些条件与`or`连接起来。如果你两者都不提供，则 Laravel 仅按角色过滤：

```rust
use laravel::db::{self, col};
use laravel::prelude::*;

#[laravel::query]
pub struct UserSearch {
    role: Option<String>,
    name: Option<String>,
    email: Option<String>,
}

pub async fn index(
    Query(search): Query<UserSearch>,
) -> laravel::Result<Json<Vec<User>>> {
    let users = db::table("users")
        .filter(col("role").eq_if_some(search.role))
        .filter(db::any_present([
            col("name").contains_if_some(search.name),
            col("email").contains_if_some(search.email),
        ]))
        .get()
        .await?;

    Ok(Json(users))
}
```

一个空的搜索表单显示了所有人。相反，不带条件的`db::any`不匹配任何行。`db::all`无条件匹配每一行。

<a name="lists-and-ranges"></a>
### 列表和范围

`is_in`和`is_not_in`采用数组、`Vec`、切片或对一的引用。空的`is_in`列表不匹配任何行，空的`is_not_in`列表匹配每一行：

```rust
let ids = vec![3, 7, 42];

db::table("users").filter(col("id").is_in(&ids));
db::table("posts").filter(col("status").is_not_in(["draft", "archived"]));
```

`between`取包含范围。它的边界可以是值或列：

```rust
db::table("users").filter(col("votes").between(1, 100));
db::table("patients").filter(col("weight").between(col("min_weight"), col("max_weight")));
```

<a name="subqueries-and-exists"></a>
### 子查询与 EXISTS

您可以将另一个查询直接传递到`is_in`以过滤子查询的结果，或者在比较需要值的任何地方传递标量子查询：

```rust
let user_id = 42;

let following = db::table("follows")
    .select(["followed_id"])
    .filter(col("follower_id").eq(user_id));

let feed = db::table("posts").filter(col("user_id").is_in(following));

let largest = db::table("orders").select([col("total").max()]);

let biggest_orders = db::table("orders").filter(col("total").eq(largest));
```

当您想在比较的左侧放置子查询或普通值时，请将其包裹在`db::expr`中。例如，此查询检索计划名为`"Pro"`的所有用户：

```rust
let plan = db::table("plans")
    .select(["name"])
    .filter(col("plans.id").eq(col("users.plan_id")));

let pro_users = db::table("users").filter(db::expr(plan).eq("Pro"));
```

要选择子查询的值作为列，请为其命名为`alias`。例如，此查询选择每个用户的姓名及其帖子总数作为`posts_count`：

```rust
let posts = db::table("posts")
    .select([col("*").count()])
    .filter(col("posts.user_id").eq(col("users.id")));

let users = db::table("users").select(("name", posts.alias("posts_count")));
```

如果要保留表的所有列并将子查询作为额外列附加，请将子查询传递给`add_select`：

```rust
let users = db::table("users").add_select([posts.alias("posts_count")]);
```

要按子查询的值对行进行排序，请在`order_by`内的子查询上调用`asc`或`desc`。例如，此查询按最近登录的方式列出用户，从最后登录的用户开始：

```rust
let last_login = db::table("logins")
    .select([col("created_at").max()])
    .filter(col("logins.user_id").eq(col("users.id")));

let users = db::table("users").order_by(last_login.desc());
```

`db::exists`匹配子查询至少返回一行的行，并且可以用`col`引用外部查询的列。例如，此查询检索至少下了一个订单的每个用户：

```rust
let customers = db::table("users")
    .filter(db::exists(db::table("orders").filter(col("orders.user_id").eq(col("users.id")))));
```

<a name="json-columns"></a>
### JSON 列

在列名中使用`->`可以读取 JSON 列，使用`[n]`可以读取数组元素：

```rust
db::table("users").filter(col("options->language").eq("en"));
db::table("users").filter(col("options->languages[0]").eq("en"));
db::table("users").filter(col("options->notifications->mentions").eq(true));
```

与文档保存的类型进行比较：数字表示 JSON 数字，字符串表示 JSON 字符串。在 SQLite 上，`col("options->size").eq("3")`与`{"size": 3}`不匹配。

您还可以使用`json_contains`、`json_has_key`、`json_length`查询 JSON 数组和对象键。与其他条件一样，`json_contains`和`json_has_key`可以用`!`来否定：

```rust
db::table("users").filter(col("options->languages").json_contains("en"));
db::table("users").filter(col("options->languages").json_contains(["en", "de"]));
db::table("users").filter(!col("options->theme").json_has_key());
db::table("users").filter(col("options->languages").json_length().gt(1));
```

在 PostgreSQL、MySQL、MariaDB 上，`json_contains`也可以匹配部分 JSON 对象，例如`col("options").json_contains(json!({ "theme": "dark" }))`。 SQLite 仅支持单个值和值数组，因此传递 JSON 对象会返回错误。

当选定的 JSON 路径包含文本时，它会解码为`String`。PostgreSQL、MySQL 和 MariaDB 以文本形式返回提取的 JSON 数字和布尔值，而 SQLite 以数字形式返回它们（布尔值的`1`或`0`），因此在条件中比较非文本 JSON 值，而不是直接选择它们。JSON`null`在每个数据库上读取为`NULL`，因此它解码为`None`并匹配`is_null`，而不是文本`"null"`。在 MySQL 和 MariaDB 上，这些读取不使用`json_unquote(json_extract(..))`上的功能索引，因此要索引 JSON 路径，请添加索引生成列并对该列进行过滤。

<a name="dates"></a>
### 日期

您可以使用`date`、`time`、`year`、`month`或`day`提取日期或时间戳列的一部分，以按该组件进行过滤或选择：

```rust
use laravel::time::civil::Date;

let halloween: Date = "2026-10-31".parse()?;

db::table("orders").filter(col("created_at").date().eq(halloween));
db::table("orders").filter(col("created_at").year().eq(2026));
```

许多日期条件与当前时间进行比较，例如逾期发票或今天下的订单。`is_past`和`is_future`将某列与`laravel::now()`进行比较。`is_today`、`is_before_today`、`is_after_today`将其日期与今天的日期进行比较：

```rust
db::table("invoices").filter(col("due_at").is_past() & col("paid_at").is_null());
db::table("orders").filter(col("created_at").is_today());
db::table("events").filter(col("starts_at").is_after_today());
```

用`!`否定条件以包括现在：`!col("starts_at").is_future()`匹配现在或更早开始的事件，`!col("due_at").is_before_today()`匹配今天或更晚到期的发票。即使条件被否定，日期列中具有`NULL`值的行也会被排除。

当条件建立时，这些助手会根据 Laravel 的应用程序时钟（UTC）进行评估。当您需要特定用户所在时区的“今天”时，请改为查询该用户一天的开始和结束之间的范围：

```rust
use laravel::time::{Dates, ToSpan};

let start = laravel::now().in_tz("America/Chicago")?.start_of_day()?;
let end = start.plus(1.day());

db::table("orders").filter(col("created_at").ge(&start) & col("created_at").lt(&end));
```

<a name="full-text-search"></a>
### 全文检索

`like`条件在大型文本列上会变慢并且无法对其匹配项进行排名。对于文章或帖子的搜索框，请改用全文搜索。 `db::search(columns, terms)` 是一个条件，匹配其列包含搜索词作为单词而不是精确子字符串的行。它在 PostgreSQL、MySQL 和 MariaDB 上运行。通过搜索过滤不会对结果进行排序，因此如果您想首先找到最相关的匹配项，请将相同的搜索传递给`order_by`：

```rust
let search = db::search(["title", "body"], "query builder");

let articles = db::table("articles").filter(search.clone()).order_by(search).limit(10);
```

这些列需要精确地在搜索列上建立全文索引。在迁移中创建[`table.full_text`](schema.md#creating-indexes)，例如`table.full_text(["title", "body"])`。

您可以通过在`db::search`上链接多种方法来自定义数据库解析搜索词的方式：

```rust
let search = db::search(["title", "body"], "\"query builder\" -legacy")
    .language("english")
    .websearch();

let articles = db::table("articles")
    .select(("title", search.relevance().alias("score")))
    .filter(search.clone())
    .order_by(search)
    .limit(10);
```

| 方法 | 数据库 | 描述 |
| --- | --- | --- |
| `websearch()` | PostgreSQL | 搜索引擎语法：短语的引号，`or`和`-`排除单词 |
| `phrase()` | PostgreSQL | 将相邻的单词按顺序匹配 |
| `language(name)` | PostgreSQL | 设置文本搜索配置（默认`english`） |
| `boolean()` | MySQL、玛丽亚数据库 | 布尔模式：必填词前`+`，排除词前`-`，前缀后`*` |
| `expanded()` | MySQL、玛丽亚数据库 | 使用最佳匹配的单词扩展搜索 |
| `relevance()` | PostgreSQL、MySQL、MariaDB | 将相关性分数作为您可以选择的表达式返回 |

使用另一个数据库方法的查询在运行时会失败。 PostgreSQL 对单词进行词干处理，因此“running”会找到“run”。 MySQL 没有，所以用`boolean()`搜索`run*`来匹配单词开头。

> [!WARNING]
> MySQL 的`boolean()`模式失败，并在普通输入（例如`taylor@example.com`或`C++`）上出现语法错误。仅将其用于您的应用程序编写的术语。对于搜索框中的文本，在 MySQL 上使用默认模式，在 PostgreSQL 上使用`websearch()`。

<a name="vector-similarity"></a>
### 向量相似度

向量搜索通过含义而不是精确的单词匹配来查找行。存储每行的向量嵌入并查询最接近目标嵌入的行。向量查询在扩展名为[PG 向量](https://github.com/pgvector/pgvector)的 PostgreSQL 上以及 MariaDB 11.7 或更高版本上运行。

启用[AI SDK](ai.md#querying-embeddings)（`ai`功能）后，插入行时可以直接将纯字符串传递给`db::vector`，Laravel 在运行查询之前自动生成嵌入：

```rust
use laravel::db::{self, values};

db::table("documents")
    .insert(values! {
        title: "Napa Valley Guide",
        embedding: db::vector("Napa Valley has great wine."),
    })
    .await?;
```

`similar_to(column, embedding, min_similarity)`过滤与目标相似度至少为`min_similarity`的行，首先对最接近的匹配进行排序。余弦相似度范围为 -1 到 1，其中指向相同方向的向量得分为 1，垂直向量得分为 0，相反向量得分为 -1。传递纯字符串会自动生成并缓存搜索嵌入：

```rust
#[derive(db::FromRow)]
pub struct Document {
    id: i64,
    title: String,
}

let documents: Vec<Document> = db::table("documents")
    .similar_to("embedding", "best wineries in Napa Valley", 0.4)
    .limit(10)
    .get()
    .await?;
```

如果你已有嵌入向量（例如从另一行读回的`ai::Embedding`、`Vec<f32>`、`&[f32]`或`db::Vector`），请将其直接传递给`db::vector`或`similar_to`：

```rust
let embedding: Vec<f32> = vec![0.12, -0.53, 0.88];

let documents: Vec<Document> = db::table("documents")
    .similar_to("embedding", &embedding, 0.4)
    .limit(10)
    .get()
    .await?;
```

你搜索的嵌入必须具有与列一样多的维度。为了获得更多控制，`col("embedding").cosine_distance(...)`接受字符串或向量并返回你可以选择、过滤和排序的表达式。要了解有关生成、缓存和查询嵌入的更多信息，请查看[AISDK 使用指南](ai.md#querying-embeddings)。

<a name="ordering-grouping-limit-and-offset"></a>
## 排序、分组、限制和偏移

`order_by`方法按给定列对查询结果进行排序。传递列名按升序排序，也可以传递`col`表达式和`.asc()`或`.desc()`来选择方向。您可以链接多个`order_by`调用来按多个列进行排序：

```rust
db::table("users").order_by(col("created_at").desc()).order_by("name");
```

`latest`和`oldest`按日期列排序，最新或最旧的在前，涵盖了大多数提要和活动日志：

```rust
db::table("logins").latest("created_at").limit(10);
```

与`order_by`一样，`latest`和`oldest`也接受列表达式和原始 SQL。例如，您可以按论坛主题的最新回复对论坛主题进行排序，当主题尚未回复时返回到`created_at`：

```rust
db::table("threads").latest(db::raw!("coalesce(last_reply_at, created_at)"));
```

要按照您选择的顺序按值列表对行进行排序，例如按照您的支持团队处理票证状态的顺序，请使用`in_order_of`。其值不在列表中的行排在最后。这些值可以是字符串、数字或派生出`Enum`的枚举：

```rust
db::table("tickets").in_order_of("status", ["escalated", "open", "pending"]).order_by("id");
```

您可以使用`db::random()`对行进行随机排序：

```rust
let quote: Option<String> = db::table("quotes").order_by(db::random()).value("body").await?;
```

要从查询中删除任何现有的`order_by`子句并可以选择应用新的排序，请调用`unordered`：

```rust
let query = db::table("users").order_by("name");

let unordered_users: Vec<User> = query.clone().unordered().get().await?;
let reordered_users: Vec<User> = query.unordered().order_by("email").get().await?;
```

`group_by`和`having`方法可用于对查询结果进行分组并过滤结果组。重复`having`中的聚合表达式而不是引用其别名，因为PostgreSQL不允许在`HAVING`子句中使用列别名：

```rust
let busy_days = db::table("orders")
    .select((col("created_at").date().alias("day"), col("*").count().alias("orders")))
    .group_by([col("created_at").date()])
    .having(col("*").count().gt(100));
```

您可以使用`limit`和`offset`来限制返回的行数或跳过给定的行数。 `for_page(page, per_page)`方法使用从 1 开始的页码同时设置两者：

```rust
db::table("users").order_by("id").for_page(3, 15); // limit 15 offset 30
```

要从请求中读取当前页面并自动生成分页链接，请使用`paginate`。要了解更多信息，请查看[分页](pagination.md)指南。

要删除查询已有的限制或偏移量（例如由共享助手设置的限制或偏移量），请调用`without_limit`或`without_offset`：

```rust
let page = db::table("users").order_by("id").for_page(3, 15);

let every_user = page.without_limit().without_offset();
```

<a name="conditional-clauses"></a>
## 条件子句

有时，您可能希望仅在满足条件时应用查询子句，例如通过传入请求中的可选参数进行过滤。当布尔值为 true 时，使用`when`应用子句，当`Option`包含值时使用`when_some`应用子句：

```rust
let only_verified = true;
let per_page: Option<u64> = Some(25);

let users = db::table("users")
    .when(only_verified, |query| query.filter(!col("email_verified_at").is_null()))
    .when_some(per_page, |query, per_page| query.limit(per_page));
```

当多个查询共享相同的约束时，将它们提取到一个接受并返回`db::Builder`的辅助函数中：

```rust
use laravel::db::{self, col};

fn published(query: db::Builder) -> db::Builder {
    query.filter(col("published").eq(true) & !col("published_at").is_null())
}

let posts = published(db::table("posts")).latest("published_at").limit(10);
let count = published(db::table("posts")).filter(col("user_id").eq(42)).count().await?;
```

<a name="joins"></a>
## 加入

您可以使用`join`、`left_join`和`right_join`将其他表连接到您的查询中。每个方法都接受一个表名（带有可选别名）和一个使用与`filter`相同的条件 API 构建的连接条件。例如，此查询将订单与其用户以及任何批准的退款连接起来：

```rust
let lines = db::table("orders as o")
    .join("users as u", col("u.id").eq(col("o.user_id")))
    .left_join(
        "refunds as r",
        col("r.order_id").eq(col("o.id")) & col("r.status").eq("approved"),
    )
    .select(["o.id", "u.email", "r.amount as refunded"]);
```

对于没有连接条件的笛卡尔积，使用`cross_join`：

```rust
let variants = db::table("sizes").cross_join("colors");
```

您还可以通过给子查询指定一个别名`db::sub`来加入子查询。例如，此查询将每个用户与其最近发布的时间戳连接起来：

```rust
let latest = db::table("posts")
    .select(("user_id", col("created_at").max().alias("last_posted_at")))
    .group_by(["user_id"]);

let authors = db::table("users")
    .join(db::sub(latest, "latest"), col("latest.user_id").eq(col("users.id")))
    .select(["users.name", "latest.last_posted_at"]);
```

您也可以将`db::sub`传给`db::table`，直接从派生表中查询。

<a name="unions"></a>
## UNION 联合查询

你可以使用`db::union`（删除重复行）或`db::union_all`（保留所有行）组合两个或多个查询的结果。链接到并集的任何子句（例如`order_by`、`limit`或`filter`）都适用于组合结果集：

```rust
use laravel::db::{self, col};

let no_first_name = db::table("users").filter(col("first_name").is_null());
let no_last_name = db::table("users").filter(col("last_name").is_null());

let users = db::union([no_first_name, no_last_name]).order_by("id");
```

联合中的每个查询都可以定义自己的排序和限制。例如，此查询返回三个最大的订单以及三个最小的订单：

```rust
let largest = db::table("orders").order_by(col("total").desc()).limit(3);
let smallest = db::table("orders").order_by("total").limit(3);

let extremes = db::union_all([largest, smallest]);
```

查询必须选择相同数量的列。当你组合模型查询（`db::union([Post::query().filter(..), Post::query().filter(..)])`）时，并集返回模型。

<a name="raw-expressions"></a>
## 原始表达式

有时您可能需要插入查询生成器不直接建模的 SQL 表达式，例如窗口函数或自定义算术。使用`db::raw!`嵌入原始SQL，同时将Rust变量与`{name}`安全绑定（或用`{...name}`展开列表），如[`db::query!`](database.md#captured-bindings)。您可以在构建器需要条件、值、选定列、排序或表的任何位置传递原始表达式：

```rust
let (multiplier, minimum) = (1.5, 1000);
let seasons = [2025, 2026];

let ranked = db::table("players")
    .select(["name"])
    .add_select([db::raw!("rank() over (order by score desc)").alias("position")])
    .filter(db::raw!("score * {multiplier} > {minimum}"))
    .filter(db::raw!("season in ({...seasons})"))
    .order_by(db::raw!("score * {multiplier}").desc());
```

原始排序默认按升序排序，因此将`.desc()`链接在`db::raw!`上，而不是在 SQL 字符串中写入`DESC`。

您可以使用`&`、`|`和`!`将`db::raw!`条件与其他条件组合起来。例如，此查询检索非草稿的热门帖子：

```rust
let views = 1000;

let popular = db::table("posts").filter(db::raw!("views > {views}") & col("draft").eq(false));
```

<a name="capturing-expressions"></a>
### 捕获表达式

当你为特定于数据库的函数或运算符（例如 PostGIS 空间检查或 PostgreSQL`ltree`运算符）编写可重用辅助函数时，你不希望将列名称硬编码到 SQL 字符串中。`db::raw!`中的捕获除了绑定值之外还接受查询表达式，例如列、条件、子查询和其他原始片段。

在你的助手中接受`impl db::IntoExpr`，用`into_expr()`转换每个参数，并将其嵌入`db::raw!`中。Laravel 引用列标识符，将值绑定为参数，并自动更新表别名，无论你传递`col(...)`还是键入的[模型](models.md)列：

```rust
use laravel::db::{self, Condition, IntoExpr, col};

pub fn intersects(left: impl IntoExpr, right: impl IntoExpr) -> Condition {
    let (left, right) = (left.into_expr(), right.into_expr());

    db::raw!("st_intersects({left}, {right})").into()
}

let nearby = db::table("stores")
    .filter(intersects(col("stores.location"), delivery_zone))
    .get()
    .await?;

let nearby = Store::query()
    .filter(intersects(Store::location, delivery_zone))
    .get()
    .await?;
```

当您需要在运行时动态构造原始 SQL 时，请在验证字符串不包含不受信任的用户输入后，将字符串包裹在`AssertSqlSafe`中。 Laravel 逐字嵌入字符串，无需参数绑定：

```rust
use laravel::db::AssertSqlSafe;

let latest = true;
let function = if latest { "max" } else { "min" };

db::table("posts").select([
    db::raw!(AssertSqlSafe(format!("{function}(created_at)"))).alias("at"),
]);
```

<a name="inserts"></a>
## 插入记录

下面的写方法是通过`db::table`直接对数据库表进行操作。如果您正在使用模型，请使用[`create!`、`insert`、`upsert`](models.md#creating-models)，以便 Laravel 自动检查列并管理时间戳。

使用`insert`和`db::values!`宏可以在表中插入新行。当列名不是有效的Rust标识符时，使用带引号的字符串键将每列写为`column: value`对：

```rust
use laravel::db::{self, values};

db::table("users")
    .insert(values! {
        name: "Taylor",
        email: "taylor@example.com",
        votes: 0,
    })
    .await?;
```

要在单个语句中插入多行，请传递一个数组或`Vec`行（共`values!`行），这些行都指定相同的列。 `insert`方法返回插入的行数：

```rust
db::table("users")
    .insert([
        values! { name: "Taylor", votes: 0 },
        values! { name: "Abigail", votes: 3 },
    ])
    .await?;
```

当行来自动态集合（例如`Vec`）时，将每个项目映射到`values!`并收集到`Vec`：

```rust
let emails = vec!["taylor@example.com", "abigail@example.com", "jess@example.com"];

let rows: Vec<_> = emails
    .iter()
    .map(|email| values! { email: *email, subscribed: true })
    .collect();

db::table("subscribers").insert(rows).await?;
```

由于每个值都作为绑定参数发送，因此非常大的批量插入可能会达到数据库的参数限制（PostgreSQL 和 MySQL 上为 65,535，SQLite 上为 32,766）。对于大型导入，以块（例如`emails.chunks(1_000)`）进行迭代，并为每个块运行单独的`insert`。

如果表有自增ID，使用`insert_get_id`插入一行并立即检索其生成的键，将键列名称作为第二个参数传递（在MySQL上，这必须是表的自增列）：

```rust
let id = db::table("users").insert_get_id(values! { name: "Taylor" }, "id").await?;
```

要跳过违反唯一约束的行，请使用`insert_or_ignore`：

```rust
db::table("users")
    .insert_or_ignore([
        values! { id: 1, email: "taylor@example.com" },
        values! { id: 2, email: "abigail@example.com" },
    ])
    .await?;
```

> [!WARNING]
> `insert_or_ignore`可以抑制除重复键以外的错误。例如，MySQL 可能会用默认值替换无效值并插入行。当无效输入必然导致写入失败时使用`insert`。

要直接从另一个查询的结果插入行，请使用`insert_using`。目标列名称的填充顺序与子查询的选定列的顺序相同：

```rust
let inactive = db::table("users").select(["id", "email"]).filter(col("active").eq(false));

db::table("archived_users").insert_using(["user_id", "email"], inactive).await?;
```

<a name="upserts"></a>
### 更新插入

`upsert`方法插入尚不存在的行并更新已存在的匹配行。第一个参数提供要插入的行，第二个参数列出标识现有记录的唯一列，第三个参数列出找到匹配行时要更新的列：

```rust
db::table("flights")
    .upsert(
        [
            values! { departure: "Oakland", destination: "San Diego", price: 99 },
            values! { departure: "Chicago", destination: "New York", price: 150 },
        ],
        ["departure", "destination"],
        ["price"],
    )
    .await?;
```

标识列必须具有唯一索引。当传入行与另一个唯一索引上的现有行冲突时，`upsert`会因唯一冲突而失败。

当您需要从现有行计算更新值而不是直接替换它们时，请将`values!`作为第三个参数传递，并用`db::excluded(column)`引用传入值。使用表名称限定现有列，以便 PostgreSQL 可以将它们与传入值区分开来。例如，当路径已存在时，此更新插入会增加页面的视图计数：

```rust
db::table("page_views")
    .upsert(
        values! { path: "/", views: 1 },
        ["path"],
        values! { views: col("page_views.views") + db::excluded("views") },
    )
    .await?;
```

<a name="updates"></a>
## 更新

使用`update`和`db::values!`来修改与查询约束匹配的行。它返回受影响的行数，每个值可以是文字或列表达式：

```rust
db::table("users")
    .filter(col("id").eq(1))
    .update(values! { votes: col("votes") + 1, name: "Taylor" })
    .await?;
```

为了更新计数器或余额等数字列，查询构建器提供`increment`和`decrement`：

```rust
db::table("users").filter(col("id").eq(1)).increment("votes", 5).await?;
```

要更新 JSON 列中的单个字段而不覆盖文档的其余部分，请在列键中使用`->`语法：

```rust
db::table("users").filter(col("id").eq(1)).update(values! { "options->theme": "dark" }).await?;
```

表级更新和删除不能包含联接、`having`、并集、排序或限制。如果你需要使用这些子句限制写入，请改为通过子查询（`col("id").is_in(db::table(..))`）进行过滤。[模型查询](models.md#deleting-models)自动将查询包装在子查询中，因此它们直接支持连接、排序和限制。

<a name="update-or-insert"></a>
### 更新或插入

如果要更新现有记录或在不存在匹配记录的情况下插入该记录，请使用`update_or_insert`。第一个`values!`参数定义用于定位现有行的属性，第二个参数提供要更新或插入的值：

```rust
db::table("users")
    .update_or_insert(
        values! { email: "taylor@example.com" },
        values! { name: "Taylor", votes: 2 },
    )
    .await?;
```

因为`update_or_insert`在写入之前检查是否有匹配的行，所以两个并发请求可能都会插入。当您需要原子冲突处理时，首选[`upsert`](#upserts)。

<a name="updating-from-another-source"></a>
### 根据其他数据源更新

有时，每一行都需要不同的新值，并且这些值来自另一个表或查询。例如，一次处理一天退货的商店需要为每种产品的库存添加不同的数量。使用`update_from`可以更新一条语句中的每一个产品。向其传递值的来源、将其行与表的行配对的条件以及要设置的值：

```rust
use laravel::db::{self, col, values};

let returned = db::table("returns")
    .select(("product_id", col("quantity").sum().alias("quantity")))
    .filter(col("processed_at").is_null())
    .group_by(["product_id"]);

db::table("products")
    .update_from(
        db::sub(returned, "returned"),
        col("returned.product_id").eq(col("products.id")),
        values! { stock: col("products.stock") + col("returned.quantity") },
    )
    .await?;
```

没有匹配行的产品保留其库存。由于该语句读取两个源，因此请用其表限定你读取的每一列，如`products.stock`中。对于你更新的每一行，源最多应包含一行，因此当它可以包含更多行时，请先对其进行分组。模型查询也提供`update_from`，它设置模型的`updated_at`时间戳。

如果新值已在你的应用中，例如仓库扫描的计数，你可以将它们作为原始源传递。在 PostgreSQL、`unnest`上将列表变成行：

```rust
let ids = vec![1_i64, 2, 3];
let counts = vec![40_i64, 12, 0];

let source = db::raw!(
    "unnest(array[{...ids}]::bigint[], array[{...counts}]::bigint[]) \
     as counted (id, stock)"
);

db::table("products")
    .update_from(
        source,
        col("counted.id").eq(col("products.id")),
        values! { stock: col("counted.stock") },
    )
    .await?;
```

<a name="deletes"></a>
## 删除

使用`delete`删除符合您的查询约束的行；它返回已删除的行数。要从表中删除每一行并重置其自动增量计数器，请调用`truncate`：

```rust
db::table("users").filter(col("votes").lt(10)).delete().await?;

db::table("sessions").truncate().await?;
```

`truncate`总是清空整个表，因此在带有过滤器、连接、`having`、顺序、限制或偏移的查询上调用它会返回错误而不是运行。使用`delete`仅删除查询匹配的行。

在 PostgreSQL 上，`truncate`还会截断具有引用目标表的外键的表。在 SQLite 上，Laravel 在一个事务中删除行并重置计数器，因此使用`before_starting_transaction`注册的任何防护都适用。

<a name="connections-and-transactions"></a>
## 连接与事务

除非您使用`connection`选择另一个配置的连接，否则查询将针对您的默认数据库连接运行：

```rust
let signups = db::table("events")
    .connection("reporting")
    .filter(col("kind").eq("signup"))
    .count()
    .await?;
```

在`db::transaction`回调内，该连接上的每个查询构建器调用都会在事务中自动运行，因此所有语句一起提交或回滚：

```rust
use laravel::db::{self, col, values};

let (from, to, amount) = (1_i64, 2_i64, 25_i64);

db::transaction(async |_| {
    db::table("accounts").filter(col("id").eq(from)).decrement("balance", amount).await?;
    db::table("accounts").filter(col("id").eq(to)).increment("balance", amount).await?;

    db::table("transfers").insert(values! { from_id: from, to_id: to, amount: amount }).await?;

    Ok(())
})
.await?;
```

当连接配置为[读取和写入副本](database.md#read-and-write-connections)时，读取查询会自动使用副本。要强制特定查询从主写入器读取，请将`use_write_connection()`链接到查询上。

<a name="pessimistic-locking"></a>
### 悲观锁

当两个并发请求读取和更新同一行（例如帐户余额）时，一个写入可能会默默地覆盖另一个。在事务内部，您可以使用`lock_for_update`（阻止其他事务修改或锁定所选行，直到事务结束）或`shared_lock`（允许其他读取，同时防止修改）来防止竞争条件：

```rust
use laravel::db::{self, col};
use laravel::numeric::Decimal;

let (id, amount) = (1_i64, Decimal::from(25));

db::transaction(async |_| {
    let balance: Decimal = db::table("accounts")
        .filter(col("id").eq(id))
        .lock_for_update()
        .value("balance")
        .await?
        .or_abort(404)?;

    if balance >= amount {
        db::table("accounts").filter(col("id").eq(id)).decrement("balance", &amount).await?;
    }

    Ok(())
})
.await?;
```

锁定查询始终针对主写入器连接运行。 SQLite 不支持行级锁，但由于它一次只允许一个写入者，因此您可以使用[`db::transaction_with_attempts`](database.md#retrying-concurrency-failures)安全地重试有争议的事务。

<a name="skipping-or-failing-on-locked-rows"></a>
#### 遇到锁定行时跳过或报错

默认情况下，锁定查询会等待，直到释放冲突的锁。调用`skip_locked()`可以忽略被其他事务锁定的行，这在多个worker从共享表中领取任务时很有用，或者调用`no_wait()`在行被锁定时立即失败。在 MySQL 上，两种方法都需要 MySQL 8.0 或更高版本；在MariaDB上，`skip_locked`需要MariaDB 10.6或更高版本：

```rust
let next: Option<i64> = db::table("exports")
    .filter(col("started_at").is_null())
    .order_by("id")
    .skip_locked()
    .value("id")
    .await?;
```

<a name="locking-specific-tables"></a>
#### 锁定指定表

当查询连接其他表时，锁会覆盖它读取的每个表的行。如果你只想更改其中之一，请使用该表的名称或别名调用`lock_only`，这样其他事务仍可能锁定其余部分。例如，此查询锁定订单，但不锁定其客户。在 MySQL 上，`lock_only`需要 MySQL 8.0 或更高版本，MariaDB 会锁定每个表的行，无论：

```rust
let status: Option<String> = db::table("orders as o")
    .join("customers as c", col("c.id").eq(col("o.customer_id")))
    .filter(col("o.id").eq(42) & col("c.active").eq(true))
    .lock_for_update()
    .lock_only(["o"])
    .value("o.status")
    .await?;
```

<a name="non-key-updates"></a>
#### 非键值更新

在 PostgreSQL 上，`lock_for_update`还使其他事务在插入外键引用锁定行的行之前等待，例如锁定客户的新订单。如果你不更改锁定行的键或删除该行，请使用`lock_for_no_key_update`让这些插入通过。MySQL 和 MariaDB 没有这样的锁，所以它的工作原理类似于`lock_for_update`：

```rust
let credit: Option<i64> = db::table("customers")
    .filter(col("id").eq(7))
    .lock_for_no_key_update()
    .value("credit")
    .await?;
```

<a name="debugging"></a>
## 调试

要检查查询将发送到数据库但不执行的 SQL 和绑定参数，请调用`to_sql`：

```rust
let sql = db::table("users").filter(col("votes").gt(100)).to_sql()?;

assert_eq!(sql.text(), r#"select * from "users" where "votes" > $1"#); // On PostgreSQL.
```

每个执行的查询也会分派到您的[查询监听器](database.md#query-diagnostics)。
