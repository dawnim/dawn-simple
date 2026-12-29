# AI SDK

- [简介](#introduction)
- [配置](#configuration)
    - [Laravel Cloud](#laravel-cloud)
    - [Anthropic](#anthropic)
    - [OpenAI](#openai)
    - [Gemini](#gemini)
    - [ElevenLabs](#elevenlabs)
    - [xAI](#xai)
    - [TypeSafe](#typesafe)
    - [Ollama](#ollama)
    - [默认模型](#default-models)
    - [服务商与故障转移](#providers-and-failover)
    - [运行时指定服务商和用户密钥](#runtime-providers-and-user-keys)
    - [自定义服务商](#custom-providers)
- [提示词](#prompts)
    - [提示词选项](#prompt-options)
    - [附件](#attachments)
- [智能体](#agents)
    - [定义智能体](#defining-agents)
    - [调用智能体](#invoking-agents)
    - [提示词缓存](#prompt-caching)
- [流式传输](#streaming)
    - [HTTP 流](#http-streams)
    - [在 Rust 中消费流](#consuming-streams-in-rust)
    - [广播流式内容](#broadcasting-streams)
- [保存对话](#conversations)
- [结构化输出](#structured-output)
- [工具](#tools)
    - [定义工具](#defining-tools)
    - [并发与错误处理](#concurrency-and-errors)
    - [子智能体](#sub-agents)
    - [动态工具与服务商内置工具](#dynamic-and-provider-tools)
    - [工具选择与调用修复](#tool-choice-and-repair)
- [控制多步执行](#controlling-the-step-loop)
    - [步骤准备与停止条件](#preparing-steps-and-stop-conditions)
    - [裁剪消息](#pruning-messages)
    - [步骤中间件](#step-middleware)
- [工具调用审批](#tool-approvals)
    - [要求审批](#requiring-approval)
    - [查看审批并恢复执行](#resuming-after-approval)
    - [完整审批流程](#complete-approval-flow)
    - [将审批与工作流结合](#combining-approvals-with-workflows)
- [图像](#images)
    - [生成和编辑图像](#generating-and-editing-images)
    - [保存图像](#storing-images)
- [音频](#audio)
    - [语音合成](#generating-speech)
    - [保存音频](#storing-audio)
- [语音转写](#transcriptions)
    - [转写音频](#transcribing-audio)
    - [区分说话人](#speaker-diarization)
- [向量嵌入](#embeddings)
    - [生成嵌入向量](#generating-embeddings)
    - [多模态嵌入](#multimodal-embeddings)
    - [查询嵌入向量](#querying-embeddings)
    - [相似度搜索工具](#similarity-search-tool)
    - [缓存嵌入向量](#caching-embeddings)
    - [批处理与流式传输](#batching-and-streaming)
- [分类](#classification)
    - [是非判断](#yes-no-decisions)
    - [选择选项](#choosing-an-option)
    - [按量表评分](#rating-on-a-scale)
    - [同时提出多个问题](#asking-multiple-questions)
    - [带类型的分类结构体](#typed-classification-structs)
    - [多模态与结构化输入](#multimodal-and-structured-inputs)
    - [分类服务商与故障转移](#classification-providers-and-failover)
- [事件与链路追踪](#events-and-tracing)
- [测试](#testing)
    - [测试智能体](#testing-agents)
    - [测试图像生成](#testing-images)
    - [测试音频生成](#testing-audio)
    - [测试语音转写](#testing-transcriptions)
    - [测试向量嵌入](#testing-embeddings)
    - [测试分类](#testing-classification)

<a name="introduction"></a>
## 简介

Laravel Rust AI SDK 提供统一的 API，可接入 OpenAI、Anthropic、Google Gemini、ElevenLabs、xAI 和 Laravel Cloud 等 AI 服务商。你可以构建支持工具调用和结构化输出的多步智能体，向浏览器流式发送响应，生成图像，合成语音、转写音频，生成嵌入向量并对内容进行分类。

例如，客服应用可以为智能体定义指令和工具，然后在应用的任意位置向它发送提示词：

```rust
use laravel::ai;

#[ai::agent(
    model = "claude-sonnet-5-5",
    instructions = "You are a concise customer support assistant.",
    tools = [lookup_order],
)]
pub struct SupportAgent;

#[ai::tool]
async fn lookup_order(order_id: u64) -> laravel::Result<String> {
    // Load the order from your database...
    Ok(format!("Order #{order_id} is out for delivery."))
}
```

提示词智能体并检查返回的`Response<T>`的输出、Token 用量和步骤历史记录：

```rust
use laravel::ai::Agent;

use crate::ai::agents::SupportAgent;

let response = SupportAgent.prompt("Where is order #42?").await?;

// response.output               -> "Order #42 is out for delivery."
// response.usage.total_tokens() -> total tokens used across all steps
// response.steps.len()          -> number of model steps taken
```

你还可以直接从路由处理函数返回`Response<T>`，或调用`.stream()`将服务器发送的事件流式传输到浏览器。

当模型调用`lookup_order`时，Laravel 验证参数，运行函数，将工具的输出反馈给模型，并继续直到模型完成回答。你可以将你的智能体保留在`src/ai/agents/`下，将他们的共享工具保留在`src/ai/tools/`下，或者将一个工具放在使用它的智能体旁边。

<a name="configuration"></a>
## 配置

AI 支持是可选的 Cargo 特性，未使用该特性的应用不会增加编译时间。请在 `Cargo.toml` 中为 `laravel-rust` 启用 `ai` 特性：

```toml
[dependencies]
laravel-rust = { version = "1", features = ["ai"] }
```

Laravel 从`.env`文件中读取服务商设置。设置`AI_PROVIDER`选择默认文本服务商（`laravel-cloud`、`anthropic`、`openai`、`gemini`、`xai`、`ollama`或你在配置中注册的自定义名称）。你还可以为嵌入（`AI_EMBEDDINGS_PROVIDER`）、分类（`AI_CLASSIFICATION_PROVIDER`）、图像生成（`AI_IMAGES_PROVIDER`）、音频生成（`AI_AUDIO_PROVIDER`）和转写（`AI_TRANSCRIPTION_PROVIDER`）选择单独的默认服务商：

```ini
AI_PROVIDER=laravel-cloud
AI_EMBEDDINGS_PROVIDER=laravel-cloud
AI_CLASSIFICATION_PROVIDER=laravel-cloud
AI_IMAGES_PROVIDER=gemini
AI_AUDIO_PROVIDER=openai
AI_TRANSCRIPTION_PROVIDER=openai
```

<a name="laravel-cloud"></a>
### Laravel Cloud

[Laravel Cloud 模型网关](https://laravel.com/cloud/docs/model-gateway)允许你的应用通过[Laravel Cloud](https://laravel.com/cloud)上的单个托管网关跨服务商调用模型：

- **跨服务商的一个 API 密钥：** 访问 Anthropic、OpenAI、Google 等模型，无需管理单独的账户、密钥或计费周期。
- **统一余额和支出上限：**从单一信用余额中提取并设置每个密钥的每月支出限额，以防止 AI 或智能体成本失控。
- **自动环境接线：**将模型网关资源附加到 Laravel Cloud 上的环境会自动注入`LARAVEL_CLOUD_MODEL_GATEWAY_API_KEY`，并在云控制台中进行使用情况跟踪。

由于`laravel-cloud`是文本、嵌入和分类的默认服务商，因此本地开发只需要网关密钥。从 Cloud 控制台或使用 Cloud CLI 创建一个并将其添加到`.env`：

```ini
LARAVEL_CLOUD_MODEL_GATEWAY_API_KEY=your-gateway-key
```

模型 ID 使用`provider/model`格式，如`anthropic/claude-sonnet-5-5`或`openai/gpt-6.2-sol`。Laravel 通过网关的 Anthropic 消息端点路由 Claude 模型，并通过无状态 Open Responses 自动路由其他模型。

请求默认转到`https://gateway.laravel.cloud`（`LARAVEL_CLOUD_MODEL_GATEWAY_URL`），你可以用`LARAVEL_CLOUD_MODEL`、`LARAVEL_CLOUD_CHEAPEST_MODEL`、`LARAVEL_CLOUD_SMARTEST_MODEL`、`LARAVEL_CLOUD_EMBEDDING_MODEL`（默认为`amazon/nova-2-multimodal-embeddings`）和`LARAVEL_CLOUD_CLASSIFICATION_MODEL`（默认为`cloudflare/clef-2`）覆盖默认和级别模型。

<a name="anthropic"></a>
### Anthropic

要使用 Anthropic 的消息 API，请在`.env`文件中设置`ANTHROPIC_API_KEY`并将`AI_PROVIDER`切换为`anthropic`。你还可以通过环境变量配置默认模型或层级模型（`Model::Cheapest`和`Model::Smartest`）：

```ini
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=your-api-key
ANTHROPIC_MODEL=claude-sonnet-5-5
```

用`ANTHROPIC_CHEAPEST_MODEL`和`ANTHROPIC_SMARTEST_MODEL`覆盖层模型，或者用`ANTHROPIC_BASE_URL`指向自定义端点。

<a name="anthropic-beta-headers"></a>
#### Beta 请求头

Anthropic 首先在测试版中发布一些功能，通过`anthropic-beta`HTTP 消息头启用。要随你的 Anthropic 请求发送测试消息头（或任何自定义消息头），请在`src/app.rs`中自定义`anthropic`服务商：

```rust
use laravel::config::ai::{Ai, Anthropic};

.with_config(|config, env| {
    let mut ai = Ai::from_env(env);

    ai.add_provider(
        "anthropic",
        Anthropic::from_env(env)
            .header("anthropic-beta", "server-side-fallback-2026-07-01"),
    );

    config.set(ai);
})
```

要同时启用多个测试版功能，请在一个标题中列出它们的名称，并用逗号分隔。如果你只想在某些提示词上使用 beta 消息头，请在其自己的服务商名称下注册配置，然后使用`.provider(...)`选择它。

如果测试版功能还需要在请求正文中有自己的字段，请将其传递到`anthropic`和`provider_options`下：

```rust
use laravel::ai::{self, ProviderOptions};
use serde_json::json;

let options = ProviderOptions::new()
    .set("anthropic", "fallbacks", json!("default"));

let response = ai::prompt("What drives the vacancy loss in this deal?")
    .provider("anthropic")
    .provider_options(options)
    .await?;
```

<a name="openai"></a>
### OpenAI

要使用 OpenAI 的 Responses API，请设置`OPENAI_API_KEY`并将`AI_PROVIDER`切换为`openai`：

```ini
AI_PROVIDER=openai
OPENAI_API_KEY=your-api-key
OPENAI_MODEL=gpt-6.2-sol
```

用`OPENAI_CHEAPEST_MODEL`和`OPENAI_SMARTEST_MODEL`覆盖层模型，用`OPENAI_EMBEDDING_MODEL`（默认为`text-embedding-3-small`）和`OPENAI_EMBEDDING_DIMENSIONS`设置默认嵌入模型和尺寸，或者用`OPENAI_IMAGE_MODEL`，`OPENAI_AUDIO_MODEL`和`OPENAI_TRANSCRIPTION_MODEL`覆盖默认媒体模型。

<a name="gemini"></a>
### Gemini

要使用 Google 的 Gemini 交互 API，请设置`GEMINI_API_KEY`并将`AI_PROVIDER`切换为`gemini`：

```ini
AI_PROVIDER=gemini
GEMINI_API_KEY=your-api-key
GEMINI_MODEL=gemini-4-neon
```

用`GEMINI_CHEAPEST_MODEL`和`GEMINI_SMARTEST_MODEL`覆盖层模型，用`GEMINI_EMBEDDING_MODEL`（默认为`gemini-embedding-2`）和`GEMINI_CLASSIFICATION_MODEL`（默认为`gemini-decision-2`）覆盖嵌入或分类模型，用`GEMINI_IMAGE_MODEL`，`GEMINI_AUDIO_MODEL`和`GEMINI_TRANSCRIPTION_MODEL`覆盖媒体模型，或设置`GEMINI_URL`以使用自定义基本 URL。

<a name="elevenlabs"></a>
### ElevenLabs

要使用 ElevenLabs 生成语音或转写音频，请设置`ELEVENLABS_API_KEY`并在`eleven`处点`AI_AUDIO_PROVIDER`或`AI_TRANSCRIPTION_PROVIDER`：

```ini
AI_AUDIO_PROVIDER=eleven
AI_TRANSCRIPTION_PROVIDER=eleven
ELEVENLABS_API_KEY=your-api-key
```

你可以使用`ELEVENLABS_AUDIO_MODEL`（默认为`eleven_multilingual_v2`）和`ELEVENLABS_TRANSCRIPTION_MODEL`（默认为`scribe_v2`）覆盖默认模型，或设置`ELEVENLABS_URL`以定位自定义基本 URL。ElevenLabs 仅支持音频生成和转写。

<a name="xai"></a>
### xAI

要使用 xAI 的 Grok 模型生成文本或图像，请设置`XAI_API_KEY`并在`xai`处点`AI_PROVIDER`或`AI_IMAGES_PROVIDER`：

```ini
AI_PROVIDER=xai
AI_IMAGES_PROVIDER=xai
XAI_API_KEY=your-api-key
```

你可以使用`XAI_MODEL`、`XAI_CHEAPEST_MODEL`和`XAI_SMARTEST_MODEL`覆盖默认和分层文本模型，使用`XAI_IMAGE_MODEL`（默认为`grok-imagine-image-2.0`）覆盖图像模型，或设置`XAI_URL`以定位自定义基本 URL。

<a name="typesafe"></a>
### TypeSafe

直接调用 TypeSafe 的 Jev 分类模型，设置`TYPESAFE_API_KEY`并将`AI_CLASSIFICATION_PROVIDER`切换为`typesafe`：

```ini
AI_CLASSIFICATION_PROVIDER=typesafe
TYPESAFE_API_KEY=your-api-key
TYPESAFE_CLASSIFICATION_MODEL=jev-1.14.0
```

你可以设置`TYPESAFE_URL`来定位自定义基本 URL。TypeSafe 是一个分类服务商，不支持文本生成或嵌入。

<a name="ollama"></a>
### Ollama

要通过其 OpenAI 兼容的 Chat Completions API 运行带有 Ollama 的本地模型，请设置`AI_PROVIDER=ollama`并选择你要运行的模型。Laravel 默认连接`http://localhost:11434/v1`：

```ini
AI_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.2
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
```

<a name="default-models"></a>
### 默认模型

每个内置服务商都定义了`Model::Cheapest`、`Model::Balanced`（未指定模型时使用）和`Model::Smartest`层的默认文本模型：

<div style="overflow-x: auto; white-space: nowrap;">

| 服务商 | 成本最低 | 均衡 | 能力最强 |
| --- | --- | --- | --- |
| Laravel Cloud | `anthropic/claude-haiku-5-5` | `anthropic/claude-sonnet-5-5` | `anthropic/claude-fable-5-2` |
| Anthropic | `claude-haiku-5-5` | `claude-sonnet-5-5` | `claude-fable-5-2` |
| OpenAI | `gpt-6-luna` | `gpt-6.2-sol` | `gpt-6.3-astra` |
| Gemini | `gemini-3.5-flash-lite` | `gemini-4-hydrogen` | `gemini-4-carbon` |
| xAI | `grok-4.20-non-reasoning` | `grok-4.7` | `grok-4.7` |
| Ollama | `llama3.2` | `llama3.2` | `llama3.2` |

</div>

支持[图片](#images)、[音频](#audio)或[转写](#transcriptions)的服务商定义默认媒体模型：

<div style="overflow-x: auto; white-space: nowrap;">

| 服务商 | 图像 | 音频 | 语音转写 |
| --- | --- | --- | --- |
| OpenAI | `gpt-image-2.6-flare` | `gpt-4o-mini-tts` | `gpt-transcribe` |
| Gemini | `gemini-nano-banana-3` | `gemini-3.8-flash-lite-tts` | `gemini-3.5-transcribe` |
| ElevenLabs | - | `eleven_multilingual_v2` | `scribe_v2` |
| xAI | `grok-imagine-image-2.0` | - | - |

</div>

支持[嵌入](#embeddings)的服务商还定义了默认的嵌入模型：

<div style="overflow-x: auto; white-space: nowrap;">

| 服务商 | 模型 |
| --- | --- |
| Laravel Cloud | `amazon/nova-2-multimodal-embeddings` |
| OpenAI | `text-embedding-3-small` |
| Gemini | `gemini-embedding-2` |
| Ollama | `nomic-embed-text` |

</div>

支持[分类](#classification)的服务商定义了一个默认的决策模型：

<div style="overflow-x: auto; white-space: nowrap;">

| 服务商 | 模型 |
| --- | --- |
| Laravel Cloud | `cloudflare/clef-2` |
| TypeSafe | `jev-1.14.0` |
| Gemini | `gemini-decision-2` |

</div>

<a name="providers-and-failover"></a>
### 服务商与故障转移

当环境变量不够时，例如当你想要注册 OpenAI 兼容的网关或配置跨服务商的自动故障转移时，请在`src/app.rs`中自定义`laravel::config::ai::Ai`。从`Ai::from_env(env)`开始，只添加你需要的服务商：

```rust
use laravel::config::ai::{Ai, OpenAiCompatible, ProviderConfig};

.with_config(|config, env| {
    let mut ai = Ai::from_env(env);

    ai.add_provider(
        "groq",
        OpenAiCompatible::new("https://api.groq.com/openai/v1")
            .api_key(env.get("GROQ_API_KEY").unwrap_or_default())
            .default_model("llama-3.3-70b-versatile"),
    );

    ai.add_provider(
        "resilient",
        ProviderConfig::failover(["anthropic", "openai", "groq"]),
    );

    ai.default = "resilient".into();

    config.set(ai);
})
```

每当服务商返回暂时性故障（例如速率限制（`429`）、过载错误（`529`）、服务器错误（`5xx`）或连接失败）时，故障转移服务商会按顺序尝试每个目标）。故障转移永远不会重试客户端验证错误（`400`），并且在流已经将 Token 发送给调用者之后永远不会切换服务商。

不要在跨故障转移服务商运行的智能体上硬编码模型 ID，而是传递模型层，例如`Model::Cheapest`、`Model::Balanced`或`Model::Smartest`：

```rust
use laravel::ai::{self, Model};

let response = ai::prompt("Classify this ticket.")
    .provider("resilient")
    .model(Model::Cheapest)
    .await?;
```

故障转移列表中的每个服务商将`Model::Cheapest`、`Model::Balanced`（服务商的默认模型）和`Model::Smartest`解析为其自己配置的层模型。

<a name="runtime-providers-and-user-keys"></a>
### 运行时指定服务商和用户密钥

某些多租户应用允许每个工作区或用户提供自己的 API 密钥，而不是共享环境中的一个密钥。你可以在任何提示词或智能体上将内置服务商配置直接传递到`provider`，而不是在`src/app.rs`中全局注册服务商：

```rust
use laravel::ai;
use laravel::config::ai::Gemini;

pub async fn summarize(api_key: &str, text: &str) -> laravel::Result<String> {
    let response = ai::prompt(format!("Summarize this document:\n\n{text}"))
        .provider(Gemini::with_api_key(api_key))
        .await?;

    Ok(response.output)
}
```

每个内置服务商结构都提供`with_api_key`构造函数（`Anthropic::with_api_key`、`OpenAi::with_api_key`、`Gemini::with_api_key`和`LaravelCloud::with_api_key`）以及可链接的设置器（例如`base_url`和`default_model`）。对于 OpenAI 兼容的端点，直接传递`OpenAiCompatible::new("https://api.groq.com/openai/v1").api_key(key)`。

Laravel 为单次运行构建这些服务商，并且从不将它们缓存在应用注册表中，因此一个租户的凭据不会泄漏到另一个请求。

要在不匹配数组类型的情况下跨不同运行时或配置的服务商进行故障转移，请在`provider`之后链接`fallback`：

```rust
use laravel::ai::{self, Model};
use laravel::config::ai::{Anthropic, Gemini};

pub async fn answer(anthropic_key: &str, gemini_key: &str, question: &str) -> laravel::Result<String> {
    let response = ai::prompt(question)
        .provider(Anthropic::with_api_key(anthropic_key))
        .fallback(Gemini::with_api_key(gemini_key))
        .fallback("openai")
        .model(Model::Balanced)
        .await?;

    Ok(response.output)
}
```

当可重用智能体为特定租户运行时，将租户的密钥存储在智能体结构体中并从`Agent::options`返回。Laravel 在智能体工具循环的每个步骤中重用该服务商：

```rust
use laravel::ai::{Agent, AgentOptions};
use laravel::config::ai::Anthropic;

pub struct WorkspaceAssistant {
    pub api_key: String,
}

impl Agent for WorkspaceAssistant {
    type Output = String;

    fn instructions(&self) -> String {
        "You answer questions about this workspace.".into()
    }

    fn options(&self) -> AgentOptions {
        AgentOptions::default()
            .provider(Anthropic::with_api_key(&self.api_key))
    }
}
```

如果你在运行时构建了自定义的`TextProvider`实例，则可以使用`ai::custom_provider(instance)`或`ProviderTarget::custom_named("name", instance)`将其直接传递给`provider`。在测试中，`ai::fake()`仍然拦截传递运行时服务商的调用，因此你的测试套件永远不会发送实时 HTTP 请求。

<a name="custom-providers"></a>
### 自定义服务商

要集成内部网关或其他模型服务商，请实施`TextProvider`并在`src/app.rs`或[服务提供者](packages.md#service-providers)中的`app.ai()`上注册驱动。`TextProvider`一次处理一个模型步骤，而 Laravel 的循环仍然在其之上运行工具、结构化输出重试、中间件、批准和流：

```rust
use laravel::ai::{StepEvent, StepRequest, StepResponse, StepStream, TextProvider};
use laravel::http::client;
use serde::Deserialize;
use serde_json::json;

struct InternalGateway {
    endpoint: String,
}

#[derive(Deserialize)]
struct GatewayReply {
    text: String,
}

impl TextProvider for InternalGateway {
    async fn stream_step(
        &self,
        request: &StepRequest,
    ) -> laravel::Result<StepStream> {
        let reply: GatewayReply = client::post(&self.endpoint)
            .json(json!({
                "model": request.model,
                "messages": request.messages,
            }))
            .await?
            .json()?;

        let response = StepResponse::text(
            &reply.text,
            &request.provider,
            &request.model,
        );

        let stream = futures_util::stream::iter([
            Ok(StepEvent::TextDelta {
                id: "0".into(),
                delta: reply.text,
            }),
            Ok(StepEvent::Finish(response)),
        ]);

        Ok(Box::pin(stream))
    }
}
```

`stream_step`返回以`StepEvent::Finish(StepResponse)`结尾的`StepEvent`项的流（例如`StepEvent::TextDelta`表示增量文本块），其中包含已完成的步骤的文本、服务商名称和模型 ID。你只需执行`stream_step`即可；`TextProvider::generate_step`自动收集流，但当你的服务商有更快的非流端点时，你可以覆盖它。

在`src/app.rs`中注册`extend`的驱动，并在`Ai`中指向一个指定的服务商：

```rust
// src/app.rs
use laravel::config::ai::{Ai, ProviderConfig};

Application::configure()
    .with_config(|config, env| {
        let mut ai = Ai::from_env(env);

        ai.add_provider(
            "gateway",
            ProviderConfig::custom("internal-gateway")
                .default_model("internal-v1"),
        );

        config.set(ai);
    })
    .with_services(|app| {
        app.ai().extend("internal-gateway", async |_app, _definition| {
            Ok(InternalGateway {
                endpoint: "https://llm.internal".into(),
            })
        });
    })
```

Laravel 在第一次使用时延迟调用工厂，传递[容器](container.md)和服务商的`definition`，以便你可以解析共享单例或从定义中读取自定义设置。

如果你在包中运送自定义服务商，请通过在[服务提供者的](packages.md#service-providers)`register`方法中调用`app.ai().extend(...)`来注册驱动，以便应用可以在其`Ai`配置中按名称引用它。

<a name="prompts"></a>
## 提示词

当你需要快速生成而不需要定义专用智能体结构时，请调用`ai::prompt`获取纯文本，或者当你需要系统指令、工具或结构化输出时调用`ai::agent`。两者都返回一个`PendingPrompt`，你可以`.await`或`.stream()`：

```rust
use laravel::ai;

let summary = ai::prompt("Summarize this changelog in two bullets.")
    .await?
    .output;
```

当调用需要系统指令时使用`ai::agent`：

```rust
use laravel::ai;

let response = ai::agent("You are a terse technical editor.")
    .prompt("Tighten this paragraph: ...")
    .await?;
```

<a name="prompt-options"></a>
### 提示词选项

一次性提示词和命名智能体都会返回`PendingPrompt`，其生成设置可以在等待之前配置。你可以选择服务商和模型 ID，用`temperature`或`top_p`调整采样，用`max_tokens`限制输出长度，用`max_steps`限制工具调用循环，并设置请求`timeout`：

```rust
use laravel::ai;
use laravel::time::ToSpan;

let response = ai::prompt("Summarize this changelog in two bullets.")
    .provider("anthropic")
    .model("claude-sonnet-5-5")
    .max_tokens(300)
    .timeout(30.seconds())
    .await?;
```

你可以传递模型层（`Model::Cheapest`、`Model::Balanced`或`Model::Smartest`）和链`fallback`服务商来尝试主服务商失败的情况，而不是硬编码特定于服务商的模型 ID：

```rust
use laravel::ai::{self, Model};

let response = ai::prompt("Classify this support ticket.")
    .provider("anthropic")
    .fallback("openai")
    .model(Model::Cheapest)
    .await?;
```

对于具有推理能力的模型，你还可以控制模型花费多少思考力`reasoning`（`ReasoningEffort::Low`、`Medium`或`High`）：

```rust
use laravel::ai::{self, Model, ReasoningEffort};

let response = ai::prompt("Debug why this SQL query produces duplicate rows.")
    .model(Model::Smartest)
    .reasoning(ReasoningEffort::High)
    .await?;
```

<a name="attachments"></a>
### 附件

要随提示词发送图像、PDF 或其他文档，请在任意`PendingPrompt`上将`ai::Attachment`传递至`.attach(...)`。

当内存中已有文件内容时使用`Attachment::from_bytes`，或者通过 URL 传递远程图像或文档时使用`Attachment::from_url`：

```rust
use laravel::ai::{self, Attachment};

let response = ai::prompt("Extract the invoice total from this PDF.")
    .attach(Attachment::from_bytes(pdf_bytes, "application/pdf"))
    .await?;

let description = ai::prompt("Describe what is shown in this screenshot.")
    .attach(Attachment::from_url("https://example.com/screen.png", "image/png"))
    .await?;
```

要从默认[存储磁盘](filesystem.md)、指定存储磁盘或相对于应用基本路径的本地路径附加文件，请使用`Attachment::from_storage`、`Attachment::from_storage_disk`或`Attachment::from_path`。每个都从路径推断 MIME 类型和文件名，并在提示词运行时读取文件：

```rust
use laravel::ai::{self, Attachment};

let response = ai::prompt("Summarize the line items on this invoice.")
    .attach(Attachment::from_storage("invoices/2026-04.pdf"))
    .await?;

let report = Attachment::from_storage_disk("s3", "reports/q1.pdf");
let terms = Attachment::from_path("resources/terms.pdf");
```

要从多部分表单提交中附加[上传的文件](requests.md#files)，请将`&input.receipt`直接传递给`.attach(...)`。Laravel 在请求运行时延迟读取上传内容，`ai::embed`、`ai::classify`、`ai::image`、`ai::transcribe`也是如此：

```rust
use laravel::ai;

let response = ai::prompt("Extract the merchant name and total from this receipt.")
    .attach(&input.receipt)
    .await?;
```

当你需要自定义显示文件名或覆盖任何附件（包括`Attachment::from_upload(&input.receipt)`）、链`.name(...)`和`.content_type(...)`上推断的 MIME 类型时：

```rust
use laravel::ai::Attachment;

let invoice = Attachment::from_storage("exports/42.bin")
    .name("invoice-42.pdf")
    .content_type("application/pdf");
```

<a name="agents"></a>
## 智能体

虽然一次性提示词非常适合快速生成，但大多数 AI 功能都无法满足单个提示词调用的需求。当你想要打包可重用指令、工具、模型配置或结构化输出以便可以在路由处理函数、排队任务和测试之间共享它们时，请定义专用智能体结构。将智能体视为专注的助手（例如工单汇总器、计费专家或文档助手），你只需配置一次即可在应用需要的地方进行提示。

<a name="defining-agents"></a>
### 定义智能体

按照惯例，将你的智能体放在`src/ai/agents/`中，将他们共享的工具放在`src/ai/tools/`中（或者将工具放在使用它的智能体旁边）。

当智能体有固定指令并且没有每次调用状态时，直接将`#[ai::agent]`应用于单元结构。可以在属性中声明其`instructions`、`output`、`tools`、`middleware`以及模型选项：

```rust
// src/ai/agents/ticket_summarizer.rs
use laravel::ai::{self, Agent};

#[ai::agent(
    provider = "anthropic",
    model = "claude-sonnet-5-5",
    instructions = "Summarize incoming support tickets in two concise sentences.",
    max_steps = 4,
)]
pub struct TicketSummarizer;
```

当智能体需要每次调用状态、动态指令或自定义循环挂钩时，请在结构体上实现`Agent`特征，并将`#[ai::agent]`放在`impl`块上：

```rust
use laravel::ai::{self, Agent};
use laravel::prelude::*;

use crate::models::User;

pub struct BillingAgent {
    pub user: User,
}

#[ai::agent(
    provider = "anthropic",
    model = "claude-sonnet-5-5",
    max_steps = 10,
    timeout = 60.seconds(),
)]
impl Agent for BillingAgent {
    fn instructions(&self) -> String {
        format!("You help {} with invoices and refunds.", self.user.name)
    }
}
```

<a name="invoking-agents"></a>
### 调用智能体

定义智能体后，在其实例上调用`.prompt(...)`并在应用中的任何位置等待结果，例如路由处理函数、排队任务或控制台命令：

```rust
use laravel::ai::Agent;

use crate::ai::agents::TicketSummarizer;

let response = TicketSummarizer
    .prompt(&ticket.body)
    .await?;

let summary = &response.output;
```

在等待之前，可以通过`PendingPrompt`构建器为单次调用覆盖`#[ai::agent(...)]`中声明的任何选项：

```rust
use laravel::ai::Agent;

use crate::ai::agents::BillingAgent;

let response = BillingAgent { user }
    .prompt("Why was my invoice higher this month?")
    .model("claude-opus-5-5")
    .max_steps(5)
    .await?;
```

你还可以在通过链接`.attach(...)`提示词智能体时包含[附件](#attachments)：

```rust
use laravel::ai::{Agent, Attachment};

use crate::ai::agents::BillingAgent;

let response = BillingAgent { user }
    .prompt("Review the line items on this invoice.")
    .attach(Attachment::from_storage("invoices/2026-04.pdf"))
    .await?;
```

#### 检查响应

`Response<T>`将解析后的`output`（纯文本智能体的`String`，或你的[结构化输出](#structured-output)类型）与原始的最后步骤`text`一起保存，从网络搜索工具收集的任何模型`reasoning`，`citations`，以及回答的`provider`和`model`：

```rust
let response = BillingAgent { user }
    .prompt("Why was my invoice higher this month?")
    .await?;

// Plain-text responses implement Display and AsRef<str>...
let reply = &response.output;

if !response.reasoning.is_empty() {
    tracing::debug!(reasoning = %response.reasoning, "Model reasoning");
}

for citation in &response.citations {
    tracing::info!(url = %citation.url, "Cited source");
}
```

#### Token 用量与执行步骤

每个响应都会汇总`response.usage`中所有步骤的 Token 计数。`input_tokens`保存发送到模型的提示词 Token 总数（包括任何缓存的 Token），`output_tokens`保存生成的输出 Token 总数（包括任何推理 Token），`total_tokens()`返回它们的总和：

```rust
tracing::info!(
    provider = %response.provider,
    model = %response.model,
    input_tokens = response.usage.input_tokens,
    output_tokens = response.usage.output_tokens,
    total_tokens = response.usage.total_tokens(),
    steps = response.steps.len(),
    stopped_by = ?response.stopped_by,
    "Agent run completed",
);
```

当服务商报告[提示词缓存](#prompt-caching)或推理使用时，`cache_read_input_tokens`、`cache_write_input_tokens`和`reasoning_tokens`保存这些可选计数。当需要获取既没有从缓存读取也没有写入缓存的输入 Token 数量时，调用`uncached_input_tokens()`：

```rust
let cached = response.usage.cache_read_input_tokens.unwrap_or(0);
let uncached = response.usage.uncached_input_tokens();
```

一些服务商还报告影响请求成本的详细信息，但不是 Token 计数，例如 Anthropic 的`speed`和网络搜索计数。每个步骤的`raw_usage`将服务商自己的`usage`对象保存为`serde_json::Value`，因此你可以读取服务商发送的任何字段：

```rust
for step in &response.steps {
    let speed = step.raw_usage["speed"].as_str();
    let searches = step.raw_usage["server_tool_use"]["web_search_requests"].as_u64();

    tracing::info!(step = step.number, speed, searches, "Step finished");
}
```

`raw_usage`内的密钥因服务商而异。服务商未发送的密钥读取为`null`，因此`as_str`和`as_u64`为其返回`None`。

`response.steps`按顺序记录每个完成的模型轮对话，而`response.stopped_by`告诉你循环结束的原因（例如`StoppedBy::Model`、`StoppedBy::MaxSteps`或`StoppedBy::Approval`）。

#### 从处理函数返回响应

`Response<T>`实现了`IntoResponse`，因此你可以直接从路由处理函数返回等待的提示：

```rust
use laravel::ai::{self, Agent};
use laravel::prelude::*;

use crate::ai::agents::TicketSummarizer;

#[laravel::input]
pub struct SummarizeTicket {
    #[validate(required)]
    pub ticket: String,
}

pub async fn summarize(
    Valid(input): Valid<SummarizeTicket>,
) -> laravel::Result<ai::Response<String>> {
    TicketSummarizer.prompt(&input.ticket).await
}
```

等待`.prompt(...).await`等待完整生成完成后再发送单个 HTTP 响应；它不流式传输。`Response<String>`返回`200 OK`纯文本，具有结构化输出类型的`Response<T>`返回`200 OK`JSON，为工具审批而暂停的响应返回`202 Accepted`包含`pending_approvals`的 JSON。

要在 Token 到达时将其流式传输到浏览器，请调用`.stream()`，而不是如[HTTP 流](#http-streams)所示。

<a name="prompt-caching"></a>
### 提示词缓存

当智能体每次发送长指令或许多工具定义时，请在`#[ai::agent(...)]`或调用时启用提示词缓存，以将这些块标记为服务商端缓存：

```rust
#[ai::agent(
    model = "claude-sonnet-5-5",
    cache_instructions,
    cache_tool_definitions,
)]
impl Agent for DocsAgent {
    fn instructions(&self) -> String {
        include_str!("../../docs/reference.md").into()
    }
}
```

Anthropic 将这些标志转换为短暂的`cache_control`断点，并且`response.usage`在服务商返回它们时报告`cache_write_input_tokens`和`cache_read_input_tokens`。

<a name="streaming"></a>
## 流式传输

<a name="http-streams"></a>
### HTTP 流

`PendingPrompt::stream()`返回实现`IntoResponse`的`Stream<T>`，因此你可以直接从任何路由处理函数将其作为服务器发送的事件返回：

```rust
use laravel::ai::{self, Stream};
use laravel::prelude::*;

pub async fn chat(message: String) -> Stream<String> {
    ai::agent("You are a helpful assistant.")
        .prompt(message)
        .stream()
}
```

默认情况下，Laravel 会发出带有 JSON 负载的命名 SSE 事件（`stream_start`、`text_delta`、`tool_call`、`tool_result`、`step_finish`、`finished`）：

```text
event: stream_start
data: {"type":"stream_start","invocation_id":"...","provider":"anthropic","model":"claude-sonnet-5-5"}

event: text_delta
data: {"type":"text_delta","id":"text-0","delta":"Hello"}

event: text_delta
data: {"type":"text_delta","id":"text-0","delta":", world!"}

event: finished
data: {"type":"finished","output":"Hello, world!","usage":{"input_tokens":18,"output_tokens":4}}
```

要与现有前端聊天库集成而不编写自定义 SSE 解析器，请将有线格式切换为[Vercel AI SDK 流协议](https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol)和`.vercel()`（与`useChat`兼容）或[智能体用户交互 (AG-UI) 协议](https://docs.ag-ui.com)与`.ag_ui()`（与 CopilotKit 等 AG-UI 客户端兼容）：

```rust
// Vercel AI SDK stream protocol (sets `x-vercel-ai-ui-message-stream: v1`)...
pub async fn vercel_chat(message: String) -> Stream<String> {
    ai::agent("You are a helpful assistant.")
        .prompt(message)
        .stream()
        .vercel()
}

// Agent User Interaction (AG-UI) protocol...
pub async fn ag_ui_chat(message: String) -> Stream<String> {
    ai::agent("You are a helpful assistant.")
        .prompt(message)
        .stream()
        .ag_ui()
}
```

一些 AG-UI 客户端，例如[谭栈 AI](https://tanstack.com/ai)，选择自己的`threadId`和`runId`，将它们与每个请求一起发送，并期望在响应中再次看到它们。默认情况下，Laravel 将[对话的](#conversations)ID 报告为`threadId`，并为每个提示词生成新的`runId`。如需报告客户 ID，请将其传递给`thread_id`和`run_id`：

```rust
#[laravel::input]
#[serde(rename_all = "camelCase")]
#[validate(authenticated)]
pub struct ChatInput {
    pub message: String,
    pub thread_id: String,
    pub run_id: String,
}

pub async fn chat(Valid(input): Valid<ChatInput>) -> Stream<String> {
    ai::agent("You are a helpful assistant.")
        .prompt(input.message)
        .stream()
        .ag_ui()
        .thread_id(input.thread_id)
        .run_id(input.run_id)
}
```

当浏览器在中途断开连接时，Laravel 会删除流接收器并立即取消上游服务商请求，以便你停止为未使用的 Token 付费。

要记录流式响应如何结束，请附加`on_finish`（它接收最终的`Response<T>`）和`on_error`（当流失败时（例如当服务商中途过载时）接收错误）。如果浏览器先断开连接，则 Laravel 改为运行`on_abort`：

```rust
use laravel::ai::{self, Stream};

pub async fn chat(message: String) -> Stream {
    ai::prompt(message)
        .stream()
        .on_finish(async |response| record_usage(response.usage).await)
        .on_error(async |error| record_failure(&error).await)
        .on_abort(|| tracing::info!("client disconnected mid-stream"))
}
```

<a name="consuming-streams-in-rust"></a>
### 在 Rust 中消费流

`Stream<T>`实现了`futures_util::Stream<Item = laravel::Result<Event<T>>>`，所以你可以迭代 Rust 中的事件，附加`on_finish`、`on_error`或`on_abort`回调，或者调用`.finish().await`来收集最终的`Response<T>`：

```rust
use futures_util::StreamExt;
use laravel::ai::{self, Event};

let mut stream = ai::prompt("Write a haiku about Rust.")
    .stream()
    .on_finish(|response| async move {
        tracing::info!(tokens = response.usage.total_tokens(), "stream finished");
        Ok(())
    });

while let Some(event) = stream.next().await {
    if let Event::TextDelta { delta, .. } = event? {
        print!("{delta}");
    }
}
```

流产生以下`Event<T>`变体：

- **生命周期**: `StreamStart`, `StepStart`, `StepFinish(Step)`, `Finished(Response<T>)`
- **文字**: `TextStart`, `TextDelta { id, delta }`, `TextEnd`
- **推理**: `ReasoningStart`, `ReasoningDelta { id, delta }`, `ReasoningEnd`
- **工具**: `ToolInputStart`, `ToolInputDelta`, `ToolInputError`, `ToolCall(ToolCall)`, `ToolResult { result, preliminary }`, `ToolApprovalRequest { pending_approvals }`
- **服务商元数据**: `ProviderTool`, `Citation(Citation)`

<a name="broadcasting-streams"></a>
### 广播流式内容

要通过 WebSocket 将智能体的输出从[排队任务](queues.md)传输到连接的浏览器，请使用[广播频道](broadcasting.md)调用`broadcast`：

```rust
use laravel::ai;
use laravel::broadcast::Channel;

let response = ai::prompt("Generate the quarterly summary.")
    .broadcast(Channel::private("reports.42")?)
    .await?;
```

每个流事件都会立即以其事件名称（例如`text_delta`和`finished`）发布到通道，一旦生成完成，`broadcast`就会解析为最终的`Response<T>`。

<a name="conversations"></a>
## 保存对话

默认情况下，智能体调用是无状态的，不会向数据库写入任何内容。要自动保留多轮聊天历史记录，你不需要在智能体上添加额外的特征或属性：创建对话表并在调用智能体时调用`.for_user(...)`。

首先，将`laravel::ai::tables!()`放入[迁移](migrations.md)文件中，创建`agent_conversations`和`agent_conversation_messages`表：

```rust
// database/migrations/0001_01_01_000004_create_agent_conversations_tables.rs
laravel::ai::tables!();
```

接下来，通过将[模型](models.md)引用（如`&user`）或`(type, id)`元组（如`("users", user_id)`）传递给`for_user`，将智能体范围限定为所有者。第一轮对话创建一个新的对话行，从打开的提示词中派生出`title`，并返回`response.conversation_id`上生成的 UUIDv7。在后续轮对话中，将该 ID 传递给`resume`，以便 Laravel 加载之前的消息并附加新轮对话：

```rust
use laravel::ai::Agent;

use crate::ai::agents::SupportAgent;
use crate::models::User;

pub async fn chat(user: &User) -> laravel::Result<String> {
    // Start a new conversation for this user...
    let first = SupportAgent
        .for_user(user)
        .prompt("Hi, my name is Taylor.")
        .await?;

    let conversation_id = first.conversation_id.expect("conversation created");

    // Continue the same conversation later...
    let second = SupportAgent
        .for_user(user)
        .resume(&conversation_id)
        .prompt("What is my name?")
        .await?;

    Ok(second.output)
}
```

当端点接受可选会话 ID（当`None`时开始新会话，当`Some`时继续）时，将其直接传递给`.conversation(...)`：

```rust
let reply = SupportAgent
    .for_user(&user)
    .conversation(input.conversation_id)
    .prompt(&input.message)
    .await?;
```

对于一次性提示词，`.conversation(input.conversation_id, &user)`在一次调用中执行相同的操作。

Laravel 在加载任何消息之前验证存储的对话的`(participant_type, participant_id)`是否与调用者匹配。如果另一个用户尝试恢复其他人的对话 ID，Laravel 将中止并`404 Not Found`。

Laravel 在其步骤完成后立即保存每条消息，而不是等到整个轮对话完成。如果多步运行中途失败或客户端断开连接，则用户的提示词和任何已完成的工具调用都会保留在数据库中。

当消息具有来自存储磁盘或本地路径的[附件](#attachments)时，Laravel 存储对每个文件的引用，并在以后的轮次中再次读取它，因此只要对话可以继续，就保留这些文件。如果文件已被删除，Laravel 会告诉模型附件不再可用并继续对话。上传的文件会与消息一起保存在数据库中，因此对于大型上传，请先[存储文件](filesystem.md)并附加`Attachment::from_storage`。

<a name="limiting-loaded-messages"></a>
#### 限制加载的消息数量

恢复对话时，Laravel 默认加载最近的 100 条消息（如果切断分割工具调用对，则裁剪任何领先的孤立工具结果消息）。要更改该窗口，请在通话中设置`#[ai::agent(...)]`中的`max_conversation_messages`或连锁`.max_conversation_messages(...)`：

```rust
#[ai::agent(
    model = "claude-sonnet-5-5",
    max_conversation_messages = 50,
)]
impl Agent for SupportAgent {
    // ...
}

// Or override it for a single turn...
let reply = SupportAgent
    .for_user(user)
    .resume(&conversation_id)
    .max_conversation_messages(25)
    .prompt("What did we decide?")
    .await?;
```

<a name="pruning-old-conversations"></a>
#### 清理旧对话

要从数据库中删除不活动的对话及其消息，请调用带有保留窗口的`ai::prune_conversations`（例如，在[计划任务](scheduling.md)内）。它返回已删除的对话数量：

```rust
use laravel::ai;
use laravel::time::ToSpan;

let deleted = ai::prune_conversations(30.days()).await?;
```

<a name="attaching-metadata"></a>
#### 附加元数据

要存储对话及其消息中特定于应用的元数据（例如`ticket_id`或`source`），请将`.meta(...)`链接到`for_user`或提示词上。Laravel 将你的键合并到`agent_conversations.meta`和`agent_conversation_messages.meta`以及框架的`provider`，`model`，`invocation_id`和`citations`字段：

```rust
use serde_json::json;

let reply = SupportAgent
    .for_user(user)
    .meta(json!({ "ticket_id": ticket.id, "source": "web" }))
    .prompt("Where is my order?")
    .await?;
```

<a name="conversation-tables"></a>
#### 数据库表

`laravel::ai::tables!()`迁移创建两个表，你也可以直接查询它们（例如，呈现用户的对话侧边栏、检查 Token 用量或查找等待批准的轮对话）。

**`agent_conversations`**（索引为`(participant_type, participant_id, updated_at)`和`(updated_at)`）：

| 专栏 | 说明 |
| --- | --- |
| `id` | UUIDv7 字符串主键 |
| `participant_type` | 拥有模型的变形名称（或自定义类型字符串） |
| `participant_id` | 拥有模型的主键（或自定义 ID 字符串） |
| `title` | 标题源自打开提示词 |
| `meta` | 用于自定义对话元数据的可为空 JSON 对象 |
| `created_at`, `updated_at` | 时间戳 |

**`agent_conversation_messages`**（索引为`(conversation_id, id)`和`(conversation_id, status, created_at)`）：

| 专栏 | 说明 |
| --- | --- |
| `id` | 自增主键 |
| `conversation_id` | 链接至`agent_conversations.id` |
| `agent` | 处理该轮对话的智能体人姓名 |
| `role` | `"system"`、`"user"`、`"assistant"`或`"tool"` |
| `status` | `"completed"`、`"awaiting_approval"`或`"failed"` |
| `content` | 用于显示或搜索的纯文本内容 |
| `payload` | 完整序列化`Message`用于回放的 JSON（工具调用、结果、推理、附件） |
| `usage` | 助手回复中可空 JSON Token 的计数 |
| `meta` | 具有`provider`、`model`、`invocation_id`、`citations`和自定义`.meta(...)`字段的可为空 JSON |
| `created_at` | 时间戳 |

<a name="structured-output"></a>
## 结构化输出

聊天回复可以使用自由文本，但许多工作流需要结构化数据来决定后续步骤或保存到数据库。例如，汇总收到的客服工单时，还需要给出置信度和可选的负责人。直接解析自然语言容易出错，Laravel 允许你要求模型返回具有明确类型的 Rust 结构体。

在`Serialize`和`Deserialize`结构上派生`ai::Schema`并将其传递给`#[ai::agent]`中的`output`。Laravel 从你的结构生成一个 JSON 模式，将其发送到模型，并将回复解析为你的类型：

```rust
use laravel::ai::{self, Schema};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketTriage {
    pub summary: String,
    pub confidence: u8,
    pub assignee: Option<String>,
}

#[ai::agent(
    model = "claude-sonnet-5-5",
    instructions = "Classify incoming customer support tickets.",
    output = TicketTriage,
)]
pub struct TriageAgent;
```

调用`TriageAgent.prompt(...)`返回`Response<TicketTriage>`，因此`response.output`已经是输入的`TicketTriage`：

```rust
let triage = TriageAgent
    .prompt("Checkout returns HTTP 500 for every card.")
    .await?
    .output;
```

#### 临时指定输出结构

当你不需要可重用的智能体结构时，你可以使用`output::<T>()`在一次性的`ai::agent`调用中请求结构化输出：

```rust
let triage = ai::agent("Classify incoming customer support tickets.")
    .output::<TicketTriage>()
    .prompt("How do I update my billing email?")
    .await?
    .output;
```

#### 枚举与字段说明

派生`ai::Schema`的枚举可以用作输出结构中的字段（或用作顶级输出本身），尊重标准 Serde 属性，例如`#[serde(rename_all = "snake_case")]`：

```rust
#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
#[serde(rename_all = "snake_case")]
pub enum Priority {
    Low,
    Normal,
    Urgent,
}

#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketTriage {
    pub priority: Priority,
    pub summary: String,
}
```

当字段或枚举变体需要名称和类型之外的额外指导时，请添加文档注释。Laravel 包含文档注释作为 JSON Schema `description`模型的字段：

```rust
#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketTriage {
    /// Lowercase team handle without a leading `@`, like "billing" or "infra".
    pub assignee: Option<String>,
}
```

#### 验证模型输出

你的 Rust 类型已经强制执行强大的基线模式：非可选字段被标记为`required`（而`Option<T>`字段是可选的），数字和布尔值必须与其类型匹配，并且枚举仅限于其声明的变体。

当你需要比类型系统表达的更严格的界限时，请向你的字段添加`#[validate(..)]`属性。支持的约束有`min`（或`min_value`）、`max`（或`max_value`）、`min_length`、`max_length`、`min_items`、`max_items`和`pattern`：

```rust
#[derive(Debug, Clone, Serialize, Deserialize, Schema)]
pub struct TicketTriage {
    #[validate(min_length = 5, max_length = 140)]
    pub summary: String,
    #[validate(min = 0, max = 100)]
    pub confidence: u8,
    pub assignee: Option<String>,
}
```

如果模型返回格式错误的 JSON 或违反`#[validate(..)]`约束，Laravel 会自动附加验证错误，并在步骤预算剩余时重试一次。如果重试也失败，则调用返回`ai::InvalidOutput`错误。

<a name="tools"></a>
## 工具

<a name="defining-tools"></a>
### 定义工具

工具使智能体能够从你的应用查找数据或在生成响应时执行操作。每个`#[ai::tool]`函数都在活动的 Laravel 应用上下文中运行，因此它可以直接查询数据库和模型，从`cache`或`storage`读取，并从容器注入服务。

用`#[ai::tool]`标记`async fn`，用文档注释记录函数及其参数，然后从智能体的`tools`方法返回它：

```rust
use laravel::ai::{self, Agent, Tools};
use serde_json::{Value, json};

use crate::models::Order;

pub struct SupportAgent;

/// Look up an order's current status.
#[ai::tool]
async fn lookup_order(
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    let order = Order::find_or_fail(order_id as i64).await?;

    Ok(json!({ "order_id": order.id, "status": order.status }))
}

#[ai::agent(model = "claude-sonnet-5-5")]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Answer questions about customer orders.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_order]
    }
}
```

每个参数的类型、文档注释和`#[validate(..)]`规则成为发送到模型的 JSON Schema。不会失败的工具可以省略`laravel::Result`并直接返回任意`Serialize`值或`ToolOutput`：

```rust
/// Return the current UTC timestamp.
#[ai::tool]
async fn current_time() -> String {
    laravel::now().to_string()
}
```

你可以在智能体的`tools`方法中将`#[ai::tool]`功能与[服务商工具](#provider-tools)混合使用，或者使用`.tool(...)`将工具附加到单个提示词调用：

```rust
// Combine custom tools and provider tools on an agent...
fn tools(&self) -> Tools<Self> {
    ai::tools![lookup_order, ai::tools::web_search()]
}

// Or attach a tool for a single prompt...
let reply = SupportAgent
    .prompt("What is the latest shipping policy for order #42?")
    .tool(ai::tools::web_search())
    .await?;
```

因为`#[ai::tool]`完好无损地保留了原来的`async fn`，所以你也可以在单元测试中直接调用`lookup_order(42).await`，而无需涉及模型。

<a name="injecting-the-agent-and-services"></a>
#### 注入智能体和服务

工具函数可以借用正在运行的智能体实例作为前导`&MyAgent`参数，并解析[服务容器](container.md)中的`Inject<T>`或`Section<T>`参数。这些注入的参数都不会出现在发送到模型的 JSON 架构中。由于工具可能会同时运行，因此智能体参数必须是共享引用：

```rust
use laravel::ai;
use laravel::container::Inject;
use serde_json::{Value, json};

use crate::services::BillingClient;

pub struct SupportAgent {
    pub tenant_id: i64,
}

/// Look up an order for the current tenant.
#[ai::tool]
async fn lookup_order(
    agent: &SupportAgent,
    billing: Inject<BillingClient>,
    /// Numeric order ID to inspect.
    #[validate(min = 1)]
    order_id: u64,
) -> laravel::Result<Value> {
    let status = billing.order_status(agent.tenant_id, order_id).await?;

    Ok(json!({ "order_id": order_id, "status": status }))
}
```

<a name="tool-context"></a>
#### 工具上下文

如果工具需要有关当前调用的元数据或想要在运行时流式传输进度更新，请添加`ToolContext`参数。与注入服务一样，`ToolContext`永远不会出现在模型的 JSON 架构中。

`ToolContext`公开`invocation_id`、`tool_call_id`和`step_number`用于记录或关联，以及`progress`在慢速工具仍在工作时发出中间进度更新：

```rust
use laravel::ai::{self, ToolContext};
use serde_json::{Value, json};

/// Generate a sales report for the given month.
#[ai::tool]
async fn build_sales_report(
    ctx: ToolContext,
    /// Month in YYYY-MM format.
    month: String,
) -> laravel::Result<Value> {
    tracing::info!(
        invocation_id = %ctx.invocation_id,
        tool_call_id = %ctx.tool_call_id,
        step = ctx.step_number,
        "Building sales report",
    );

    ctx.progress(format!("Compiling {month} report..."));

    // Run the report query...

    Ok(json!({ "month": month, "total_cents": 482_500 }))
}
```

当工具仍在运行时，进度更新会实时传输到你的客户端，并且永远不会发送到 AI 服务商，因此它们与每个服务商的工作方式相同。在 Laravel 的默认 SSE 流上，每次更新作为`tool_result`事件到达`preliminary: true`；在`.vercel()`流上，它会发出一个带有`preliminary: true`的`tool-output-available`块；在`.ag_ui()`流上，它发出`ACTIVITY_SNAPSHOT`事件（`activityType: "TOOL_OUTPUT"`）。当在没有流的情况下调用智能体时（例如，在排队任务中或使用`.await`），`ctx.progress`是静默无操作。

<a name="concurrency-and-errors"></a>
### 并发与错误处理

当模型一步请求多个工具调用时，Laravel 会同时运行它们，并按照模型请求的顺序返回结果。要限制同时运行的工具调用数量，请在智能体或单个提示词上设置`tool_call_concurrency`：

```rust
// On an agent...
#[ai::agent(model = "claude-sonnet-5-5", tool_call_concurrency = 4)]
impl Agent for SupportAgent {
    // ...
}

// Or on an individual prompt...
let reply = SupportAgent
    .prompt("Check the status of my recent orders.")
    .tool_call_concurrency(4)
    .await?;
```

要强制特定工具单独运行而不与同一步骤中的其他工具调用重叠，请将其标记为`sequential`：

```rust
/// Append an entry to the account ledger.
#[ai::tool(sequential)]
async fn record_ledger_entry(amount: i64, memo: String) -> laravel::Result<String> {
    // Write the entry...
    Ok("Recorded.".into())
}
```

工具错误遵循安全默认值，因此内部故障不会泄漏到模型提示词中。HTTP 状态为`4xx`的错误（例如`laravel::abort_with(404, "Order #999 does not exist.")`）和参数验证错误将作为失败的工具结果返回到模型，以便模型可以恢复。任何`5xx`或意外的错误都会通过`laravel::report`报告并作为`"The tool call failed."`返回到模型。

<a name="sub-agents"></a>
### 子智能体

对于复杂的工作流，可以将任务拆分给各有专长的子智能体。借助`laravel::ai::tools::agent`，可以将任意`Agent`封装为工具，由主智能体调用并分派任务。

当父模型决定委托时，它会使用`prompt`字符串调用子智能体工具。子智能体使用自己的模型、指令和工具运行，并将其最终输出返回给父智能体。例如，客户支持智能体可以将深入的计费调查委托给专门的`BillingSpecialist`智能体：

```rust
use laravel::ai::{self, Agent, Tools, tools};

#[derive(Default)]
pub struct BillingSpecialist;

#[ai::agent(model = "claude-opus-5-5")]
impl Agent for BillingSpecialist {
    fn instructions(&self) -> String {
        "Investigate billing discrepancies, refunds, and invoice history.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![lookup_invoice, calculate_proration]
    }
}

pub struct SupportAgent;

#[ai::agent(model = "claude-sonnet-5-5")]
impl Agent for SupportAgent {
    fn instructions(&self) -> String {
        "Help customers with general questions and delegate billing issues.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![
            lookup_order,
            tools::agent(
                "billing_specialist",
                "Investigate billing discrepancies, refunds, and invoice history.",
                BillingSpecialist::default,
            ),
        ]
    }
}
```

因为`tools::agent`接受构造子智能体的任何闭包，所以你可以从父智能体（例如`tenant_id`或`user_id`）捕获上下文并将其转发给专家：

```rust
fn tools(&self) -> Tools<Self> {
    let tenant_id = self.tenant_id;

    ai::tools![
        tools::agent(
            "billing_specialist",
            "Investigate billing discrepancies for the current tenant.",
            move || BillingSpecialist { tenant_id },
        ),
    ]
}
```

如果子智能体定义了[结构化输出](#structured-output)类型，Laravel 会自动将其输出序列化为 JSON，然后返回给父智能体。

<a name="dynamic-and-provider-tools"></a>
### 动态工具与服务商内置工具

除了编译时`#[ai::tool]`功能之外，Laravel 还支持在运行时构建架构的工具以及 AI 服务商托管的内置工具。

<a name="dynamic-tools"></a>
#### 动态工具

当工具的架构仅在运行时已知时（例如 MCP 工具或数据库定义的 Webhook），请使用`Tool::dynamic`构建它：

```rust
use laravel::ai::{self, Tool, ToolOutput};
use serde_json::json;

let ping = Tool::dynamic(
    "ping",
    "Check whether a service responds.",
    json!({
        "type": "object",
        "properties": { "host": { "type": "string" } },
        "required": ["host"],
    }),
    |_ctx, args| async move {
        let host = args["host"].as_str().unwrap_or_default();

        Ok(ToolOutput::text(format!("{host} is reachable.")))
    },
);

let reply = ai::agent("Check service health.")
    .tool(ping)
    .prompt("Is api.example.com reachable?")
    .await?;
```

<a name="provider-tools"></a>
#### 服务商内置工具

在 AI 服务商的基础设施上执行的内置工具位于`laravel::ai::tools`：

```rust
use laravel::ai::{Tools, tools};

let tools = Tools::new()
    .with(tools::web_search().max_uses(3))
    .with(tools::web_fetch())
    .with(tools::code_execution());
```

`ai::tools`提供`web_search()`、`web_fetch()`、`code_execution()`、`file_search(store_ids)`。Laravel Cloud 模型网关不运行服务商工具，因此`laravel-cloud`在发送请求之前拒绝它们。

<a name="tool-choice-and-repair"></a>
### 工具选择与调用修复

要强制模型在第一步调用工具，请将`ToolChoice::Required`或`ToolChoice::tool("...")`传递给`.tool_choice(...)`（或`ToolChoice::None`以禁用提示词工具）：

```rust
use laravel::ai::ToolChoice;

// Require the model to call at least one tool on the first step...
let response = SupportAgent { tenant_id: 7 }
    .prompt("Check order #42")
    .tool_choice(ToolChoice::Required)
    .await?;

// Or require a specific tool by name...
let response = SupportAgent { tenant_id: 7 }
    .prompt("Check order #42")
    .tool_choice(ToolChoice::tool("lookup_order"))
    .await?;
```

第一步完成后，Laravel 自动将强制工具选择释放回自动选择，以便模型可以写出最终答案，而不是永远循环。

如果模型幻觉工具名称或发出格式错误的参数，你可以启用`repair_unknown_tools(true)`，以便未知的工具名称成为可恢复的工具错误，列出可用的工具。对于自定义修复逻辑，例如映射别名或修复 JSON 形状，请附上`repair_tool_call`：

```rust
let response = SupportAgent { tenant_id: 7 }
    .prompt("Check order #42")
    .repair_tool_call(|failed| async move {
        if failed.tool_call.name == "get_order" {
            let mut fixed = failed.tool_call;

            fixed.name = "lookup_order".into();

            return Ok(Some(fixed));
        }

        Ok(None)
    })
    .await?;
```

<a name="controlling-the-step-loop"></a>
## 控制多步执行

Laravel 通过`.await`和`.stream()`的单步循环运行每个多步生成。你可以通过两种方式自定义该循环：用于每个智能体决策的轻量级`prepare_step`和`stop_when`挂钩，以及用于跨领域关注点（例如缓存、预算、护栏和遥测）的可重用`Middleware`。两者都在同一个`PendingStep`管道上运行并组合在一起。

<a name="preparing-steps-and-stop-conditions"></a>
### 步骤准备与停止条件

当你想要检查已完成的步骤并在发送给服务商之前调整下一步时，请使用`prepare_step`。例如，智能体可能会开始使用更便宜的模型来使用只读工具收集事实，然后切换到更强大的模型，而无需工具来获得最终答案：

```rust
use laravel::ai::{self, Agent, PendingStep, Stop};

#[derive(Default)]
pub struct ResearchAgent;

#[ai::agent(model = "claude-sonnet-5-5")]
impl Agent for ResearchAgent {
    fn instructions(&self) -> String {
        "Gather facts first, then synthesize a clear report.".into()
    }

    async fn prepare_step(&self, step: PendingStep) -> laravel::Result<PendingStep> {
        if step.number >= 3 {
            return Ok(step.with_model("claude-opus-5-5").without_any_tools());
        }

        Ok(step)
    }

    fn stop_when(&self) -> Vec<Stop> {
        vec![
            Stop::after_steps(8),
            Stop::on_token_budget(40_000),
        ]
    }
}
```

你还可以将`prepare_step`和`stop_when`附加到单个提示词调用，传递一个`Stop`条件或它们的列表：

```rust
use laravel::ai::Stop;

let response = ResearchAgent
    .prompt("Summarize Q3 churn drivers.")
    .prepare_step(|step| async move {
        Ok(step.with_max_tokens(1_024))
    })
    .stop_when([
        Stop::after_steps(6),
        Stop::on_tool_call("finish"),
        Stop::on_token_budget(25_000),
    ])
    .await?;
```

`Stop`除了`after_steps`、`on_tool_call`、`on_token_budget`之外，还提供`Stop::on_any_tool_call(["a", "b"])`、`Stop::when(|ctx| ...)`供自定义谓词使用。

提示词结束后，检查`response.stopped_by`看看循环结束的原因：

```rust
use laravel::ai::StoppedBy;

match response.stopped_by {
    StoppedBy::Model => { /* The model finished normally... */ }
    StoppedBy::MaxSteps | StoppedBy::StopCondition => { /* Hit a step or stop condition limit... */ }
    StoppedBy::Middleware => { /* Halted by step middleware... */ }
    StoppedBy::Approval => { /* Paused waiting for tool approval... */ }
    _ => {}
}
```

<a name="pruning-messages"></a>
### 裁剪消息

长的工具调用循环会累积大量的工具输出和推理块，从而增加输入 Token 成本或拥挤模型的上下文窗口。在`prepare_step`内部，调用`ai::prune_messages`从发送到模型的内存消息中删除旧的推理或工具负载，同时保持每个幸存的工具调用与其结果配对。这只会影响发送到服务商的内容，并且永远不会从持久保存的[谈话](#conversations)中删除消息。

将裁剪后的消息传递给`with_messages`（仅适用于当前步骤）或`replace_history`（将压缩后的消息列表转发到循环的后续步骤）：

```rust
use laravel::ai::{self, Keep, PendingStep, Prune};

async fn prepare_step(&self, step: PendingStep) -> laravel::Result<PendingStep> {
    if step.messages().len() > 20 {
        let pruned = ai::prune_messages(
            step.messages(),
            &Prune::default()
                .reasoning(Keep::LastMessages(1))
                .tool_calls(Keep::LastMessages(4)),
        );

        return Ok(step.replace_history(pruned));
    }

    Ok(step)
}
```

<a name="step-middleware"></a>
### 步骤中间件

当你想要包装服务商调用本身、使用缓存的响应将其短路、提前停止循环或在多个智能体之间重用一项策略时，请实施`ai::Middleware`。与 HTTP 中间件一样，每一层接收`PendingStep`和`Next`句柄并返回`StepResult`：

```rust
use laravel::ai::{Middleware, Next, PendingStep, StepResponse, StepResult};

pub struct EnforceTokenBudget {
    pub max_tokens: u64,
}

impl Middleware for EnforceTokenBudget {
    async fn handle(&self, step: PendingStep, next: Next) -> laravel::Result<StepResult> {
        if step.usage().total_tokens() >= self.max_tokens {
            return Ok(StepResult::stop());
        }

        let result = next.run(step).await?;

        Ok(result.on_complete(|response: &StepResponse| {
            tracing::info!(
                model = %response.model,
                tokens = response.usage.total_tokens(),
                "AI step completed"
            );
        }))
    }
}
```

通过`#[ai::agent(middleware = [...])]`或`Agent::middleware`将中间件附加到智能体上，或者每次调用用`.middleware(EnforceTokenBudget { max_tokens: 50_000 })`（接受单个中间件或`ai::middleware![...]`）：

```rust
use laravel::ai::{self, Agent};

#[ai::agent(
    instructions = "You are a helpful support assistant.",
    middleware = [EnforceTokenBudget { max_tokens: 50_000 }],
)]
pub struct BudgetedSupportAgent;
```

中间件可以返回`next.run(step).await?`继续，返回`StepResult::respond(response)`以使用缓存或合成阶跃响应来短路服务商，或者返回`StepResult::stop()`以使用`StoppedBy::Middleware`干净地结束循环。使用`prepare_step`和`stop_when`指定针对某一智能体的规则；当你需要包装服务商调用、缓存响应或跨智能体重复使用一项策略时，请使用`Middleware`。

<a name="tool-approvals"></a>
## 工具调用审批

<a name="requiring-approval"></a>
### 要求审批

某些工具会执行敏感或不可逆的操作，例如删除文件、发送邮件或发放退款，并且应在运行前暂停以供人工确认。将`approve`添加到`#[ai::tool]`，以便在工具执行之前始终需要批准：

```rust
use laravel::ai;
use laravel::storage;

/// Delete a file from storage.
#[ai::tool(approve)]
async fn delete_file(path: String) -> laravel::Result<String> {
    storage::delete(&path).await?;

    Ok(format!("Deleted {path}."))
}
```

当一揽子批准过于严格时，传递一个带有`approve = predicate`的谓词来检查所提出的论点并动态决定是否需要确认。谓词参数接收共享引用（`&u64`，`&String`），因此检查批准永远不会克隆参数。返回`None`立即运行该工具，而返回`Some(Approval::required(..))`暂停步骤循环并附上审核者的原因：

```rust
use laravel::ai::{self, Approval};
use laravel::prelude::*;

use crate::models::Order;
use crate::policies::order::OrderPolicy;

/// Issue a refund for an order.
#[ai::tool(approve = requires_confirmation)]
async fn issue_refund(
    agent: &BillingAgent,
    order_id: u64,
    amount: u64,
) -> laravel::Result<String> {
    let order = Order::find_or_fail(order_id).await?;

    agent.user.authorize(OrderPolicy::refund, &order).await?;

    // Process the refund...

    Ok(format!("Refunded {amount} cents on order #{order_id}."))
}

fn requires_confirmation(
    _agent: &BillingAgent,
    order_id: &u64,
    amount: &u64,
) -> Option<Approval> {
    (*amount > 5_000).then(|| {
        Approval::required(format!(
            "Refund ${:.2} on order #{order_id}?",
            *amount as f64 / 100.0
        ))
    })
}
```

批准工具调用不会检查是否允许用户执行该操作，因此请在工具内授权该操作，就像在路由处理函数中一样。本例中，`OrderPolicy`的`refund`方法决定用户是否可以退款。要了解有关编写策略的更多信息，请查看[授权指南](authorization.md#writing-policies)。

你还可以使用`.without_approval()`或`.require_approval(...)`覆盖`fn tools(&self)`中每个智能体的工具审批设置：

```rust
fn tools(&self) -> Tools<Self> {
    Tools::new()
        .with(send_notification::tool().without_approval())
        .with(delete_file::tool().require_approval("Deletion review required."))
}
```

<a name="resuming-after-approval"></a>
### 查看审批并恢复执行

当调用门控工具时，`prompt().await`干净地暂停而不执行该工具，将`response.is_awaiting_approval()`设置为`true`，并填充`response.pending_approvals`。每个`PendingApproval`为你提供工具调用的`id`、`tool`名称、建议的`arguments`和可选的`reason`：

```rust
let response = BillingAgent { user: user.clone() }
    .for_user(&user)
    .prompt("Refund $120 on order #99.")
    .await?;

if response.is_awaiting_approval() {
    for approval in &response.pending_approvals {
        // approval.id, approval.tool, approval.arguments, approval.reason...
    }
}
```

要恢复暂停的[谈话](#conversations)，请使用覆盖每个待处理工具调用的`Decisions`值来调用`.for_user(&user).resume(conversation_id).approvals(decisions)`。由于`resume`将查找范围限制为`user`，因此 Laravel 会自动强制执行对话所有权，并在其他用户拥有该对话时返回`404`：

```rust
use laravel::ai::{Decision, Decisions};

let decisions = Decisions::new()
    .with("call_abc", Decision::approve())
    .with("call_def", Decision::reject("The invoice must be retained."));

let response = BillingAgent { user: user.clone() }
    .for_user(&user)
    .resume(conversation_id)
    .approvals(decisions)
    .await?;
```

你还可以在运行该工具之前编辑模型的建议参数，或使用`.approve_remaining()`或`.reject_remaining(...)`为任何剩余的待处理调用提供后备：

```rust
use laravel::ai::Decisions;
use serde_json::json;

// Approve with edited arguments...
let decisions = Decisions::edit("call_abc", json!({ "order_id": 99, "amount": 5_000 }));

// Or approve one call and reject the rest...
let decisions = Decisions::approve("call_abc")
    .reject_remaining("Not approved.");
```

对于单次调用或批量情况，`Decisions::approve(id)`、`Decisions::approve_all()`、`Decisions::reject(id, reason)`和`Decisions::reject_all(reason)`提供简洁的简写。

如果你不使用数据库对话，请自行存储`paused.messages`（例如，在会话或缓存中）并将它们传回`resume_approvals`：

```rust
let final_response = BillingAgent { user }
    .resume_approvals(paused.messages, decisions)
    .await?;
```

如果拒绝时填写了原因，框架会把原因作为工具执行结果返回给模型，以便模型调整计划和答复。传入空原因（`""`）会直接结束循环，不再调用模型。每次待审批的工具调用都必须有对应的审批决定。提交过期的或未知的调用 ID，或漏交 ID，都会返回 `409` 错误 `ApprovalMismatch`。

在[流媒体](#streaming)期间，暂停会在 Laravel 的默认 SSE 流上发出`tool_approval_request`事件，在`.vercel()`流上发出本机工具审批部分，并在`.ag_ui()`流上发出中断。

<a name="complete-approval-flow"></a>
### 完整审批流程

在 Web 应用中，单个聊天端点可以处理新用户消息和现有对话的批准决策。下面的处理函数加载经过身份认证的用户的对话，提交新消息或用户的批准决策，并将更新后的状态返回到你的前端：

```rust
use std::collections::HashMap;

use laravel::ai::{Agent, Decision, Decisions};
use laravel::auth::Authenticated;
use laravel::prelude::*;
use serde_json::json;

use crate::ai::BillingAgent;
use crate::models::User;

#[laravel::input]
#[validate(authenticated)]
pub struct ChatInput {
    pub message: Option<String>,
    pub decisions: Option<HashMap<String, bool>>,
}

pub async fn chat(
    Authenticated(user): Authenticated<User>,
    Params(conversation_id): Params<String>,
    Valid(input): Valid<ChatInput>,
) -> laravel::Result<Json<serde_json::Value>> {
    let agent = BillingAgent { user: user.clone() }
        .for_user(&user)
        .resume(conversation_id);

    let response = if let Some(decisions) = input.decisions {
        let decisions: Decisions = decisions
            .into_iter()
            .map(|(id, approved)| match approved {
                true => (id, Decision::approve()),
                false => (id, Decision::reject("The user declined.")),
            })
            .collect();

        agent.approvals(decisions).await?
    } else if let Some(message) = input.message {
        agent.prompt(message).await?
    } else {
        return Err(laravel::abort_with(422, "Provide either a message or decisions."));
    };

    Ok(Json(json!({
        "conversation_id": response.conversation_id,
        "status": if response.is_awaiting_approval() { "awaiting_approval" } else { "complete" },
        "message": response.output,
        "approvals": response.pending_approvals,
    })))
}
```

当响应状态为`awaiting_approval`时，你的前端呈现`approvals`中的待处理调用，并将用户的选择发布回同一端点，每个工具调用 ID 为`true`或`false`：

```json
{
    "decisions": {
        "call_abc": true,
        "call_def": false
    }
}
```

<a name="combining-approvals-with-workflows"></a>
### 将审批与工作流结合

当工具审批可能需要数小时或数天的时间（例如，等待财务经理审核大额退款）时，你可以将工具审批与持久的[工作流](workflows.md)配对。由于`Response`、`Message`和`Decisions`都实现了`Serialize`和`Deserialize`，工作流可以在一个步骤中运行智能体，使用`run.wait_for`持久挂起直到审阅者响应，并在下一步中恢复智能体，而无需同时保持队列工作进程打开：

```rust
use laravel::ai::{Agent, Decisions};
use laravel::queue::Queueable;
use laravel::workflow::{Run, workflow};

use crate::ai::BillingAgent;
use crate::models::User;

#[derive(Queueable)]
pub struct ProcessRefund {
    pub user: User,
    pub order_id: u64,
}

#[workflow(name = "billing.process_refund")]
impl ProcessRefund {
    async fn handle(self, run: &Run) -> laravel::Result<()> {
        let paused = run
            .step(
                "draft refund",
                BillingAgent { user: self.user.clone() }
                    .prompt(format!("Refund order #{}", self.order_id)),
            )
            .await?;

        if paused.is_awaiting_approval() {
            let token = format!("refunds.{}.approval", self.order_id);

            run.step(
                "notify manager",
                self.notify_manager(&paused.pending_approvals),
            )
            .await?;

            let decisions = run.wait_for::<Decisions>(token).await?;

            run.step(
                "finish refund",
                BillingAgent { user: self.user.clone() }
                    .resume_approvals(paused.messages, decisions),
            )
            .await?;
        }

        Ok(())
    }
}
```

当经理审核你的申请中的待处理退款时，你的路由处理函数会将其`Decisions`传递到带有`workflow::resume`的等待工作流：

```rust
use laravel::ai::Decisions;
use laravel::auth::Authenticated;
use laravel::prelude::*;
use laravel::workflow;

use crate::models::User;

pub async fn approve_refund(
    Authenticated(user): Authenticated<User>,
    Params(order_id): Params<u64>,
) -> laravel::Result<Redirect> {
    laravel::abort_unless(user.is_manager, 403)?;

    workflow::resume(
        format!("refunds.{order_id}.approval"),
        Decisions::approve_all(),
    )
    .await?;

    Ok(Redirect::back())
}
```

由于等待 Token 是标识符而不是密钥，因此请使用[授权](authorization.md)或[签名网址](urls.md#signed-urls)保护批准路径。一旦`workflow::resume`交付决策，Laravel 唤醒工作流，重放存储的`"draft refund"`结果，而无需再次调用模型，并运行`"finish refund"`以完成智能体轮次。

<a name="images"></a>
## 图像

`ai::image`助手通过`gemini`、`openai`、`xai`或任何`OpenAiCompatible`服务商生成和编辑图像。在返回的`ImageResponse`上调用`bytes()`会为你提供原始编码图像字节（`&[u8]`，例如 PNG 或 JPEG）及其`mime_type()`，准备从 HTTP 响应返回，用`to_data_url()`或[存储在磁盘上](#storing-images)进行编码：

```rust
use laravel::ai;
use laravel::prelude::*;

let image = ai::image("A watercolor coffee shop at sunrise").await?;

let response = image
    .bytes()
    .to_vec()
    .with_header("content-type", image.mime_type());
```

因为`laravel::prelude::*`将 AI 扩展特征带入范围，所以你也可以直接将`.to_image()`链接到任何字符串上以构建相同的`PendingImage`请求：

```rust
use laravel::prelude::*;

let image = "A watercolor coffee shop at sunrise"
    .to_image()
    .landscape()
    .await?;
```

检查`image.usage`以及`image.provider`和`image.model`报告的 Token 计数（`total_tokens()`、`image_input_tokens`和`image_output_tokens`）。

<a name="generating-and-editing-images"></a>
### 生成和编辑图像

用`.square()`、`.portrait()`、`.landscape()`或`.size("16:9")`控制图像的宽高比，并用`ImageQuality::Low`、`ImageQuality::Medium`或`ImageQuality::High`选择输出质量。由于图像生成可能比文本调用需要更长的时间，因此`.timeout(...)`默认为 120 秒并接受任何持续时间跨度：

```rust
use laravel::ai::{self, ImageQuality};
use laravel::time::ToSpan;

let image = ai::image("A donut sitting on a sunlit kitchen counter")
    .landscape()
    .quality(ImageQuality::High)
    .timeout(90.seconds())
    .await?;
```

要将生成的图像直接嵌入`<img>`标签或 JSON 响应中而不先将其写入磁盘，请调用`to_data_url()`将其编码为 base64 `data:` URI：

```rust
let image = ai::image("A minimal logo for a weather app").await?;

let data_url = image.to_data_url();
// "data:image/png;base64,..."
```

<a name="editing-images"></a>
#### 编辑图像

要编辑现有图像或指导新图像的风格，请附加参考图像`.attach(...)`或`.attachments([...])`。你可以直接从存储传递`Attachment`、本地路径、URL、原始字节或请求中的`&UploadedFile`。用 OpenAI 编辑时，也可以用`.mask(...)`传递透明蒙版：

```rust
use laravel::ai::{self, Attachment};

let styled = ai::image("Make this photo look like an oil painting.")
    .attach(&input.photo)
    .landscape()
    .await?;

let edited = ai::image("Replace the background with a mountain lake.")
    .attach(Attachment::from_storage("products/mug.png"))
    .mask(Attachment::from_storage("products/mug-mask.png"))
    .provider("openai")
    .await?;
```

<a name="returning-multiple-images"></a>
#### 返回多张图像

当你传递`n`到`.provider_option(...)`时，OpenAI 和 xAI 可以在一次请求中返回多张图片。通过`response.images`、`response.len()`、`response.first()`检查每一张生成的图像：

```rust
use laravel::ai;
use serde_json::json;

let response = ai::image("A minimal logo for a weather app")
    .provider("openai")
    .provider_option("openai", "n", json!(4))
    .await?;

for generated in &response.images {
    generated.store("logos").await?;
}
```

<a name="image-providers-and-failover"></a>
#### 服务商与故障转移

使用`.provider(...)`和`.model(...)`覆盖任何调用中的服务商或模型，传递`ai::failover(["gemini", "openai"])`以在服务商不可用时自动回退，或者提供运行时服务商配置，例如`OpenAi::with_api_key(...)`或`Xai::with_api_key(...)`：

```rust
use laravel::ai;
use laravel::config::ai::OpenAi;

let image = ai::image("A minimalist mountain cabin at dusk")
    .provider(ai::failover(["gemini", "openai"]))
    .await?;

let custom = ai::image("A minimalist mountain cabin at dusk")
    .provider(OpenAi::with_api_key(&user.openai_key))
    .model("gpt-image-2.6-flare")
    .await?;
```

<a name="storing-images"></a>
### 保存图像

每个`ImageResponse`和`GeneratedImage`提供`.store(...)`和`.store_as(...)`将生成的图像写入你配置的[存储磁盘](filesystem.md)。两种方法都会返回一个`PendingMediaStore`，在等待时写入默认磁盘，或者在链接`.disk(...)`时写入指定磁盘：

```rust
use laravel::ai;

let image = ai::image("A vintage travel poster of Lisbon")
    .portrait()
    .await?;

let path = image.store("posters").await?;

let public_path = image
    .store_as("posters", "lisbon.png")
    .disk("public")
    .await?;
```

由于图像生成可能需要几秒钟的时间，因此请考虑从[排队任务](queues.md)分派它，而不是阻止 HTTP 请求。

<a name="audio"></a>
## 音频

`ai::audio`助手使用`openai`、`gemini`、`eleven`或任何`OpenAiCompatible`服务商将文本转换为语音。在返回的`AudioResponse`上调用`bytes()`会为你提供原始编码的音频文件字节（`&[u8]`，例如 MP3 或 WAV）及其`mime_type()`，准备从 HTTP 处理函数返回，嵌入带有`to_data_url()`或[存储在磁盘上](#storing-audio)的`<audio>`标签中：

```rust
use laravel::ai;
use laravel::prelude::*;

let audio = ai::audio("Welcome to your weekly digest.").await?;

let response = audio
    .bytes()
    .to_vec()
    .with_header("content-type", audio.mime_type());
```

当范围内有`laravel::prelude::*`时，你还可以直接将`.to_audio()`链接到任何字符串上：

```rust
use laravel::prelude::*;

let audio = "Welcome to your weekly digest."
    .to_audio()
    .female()
    .await?;
```

检查`audio.usage`与`audio.provider`和`audio.model`一起报告的 Token 计数。

<a name="generating-speech"></a>
### 语音合成

用`.female()`或`.male()`选择默认语音，或用`.voice(...)`传递服务商特定的语音名称或 ElevenLabs 语音 ID。你还可以用`.instructions(...)`来指导节奏、语气或重音：

```rust
use laravel::ai;

let audio = ai::audio("All hands on deck, the release is live!")
    .female()
    .instructions("Speak with warm enthusiasm.")
    .await?;

let custom = ai::audio("Your shipment arrives tomorrow morning.")
    .voice("nova")
    .provider("openai")
    .await?;
```

使用`.provider(...)`切换服务商，通过`ai::failover(["openai", "eleven"])`进行自动故障转移，或者通过服务商特定的选项，例如 ElevenLabs'`output_format`和`voice_settings`到`.provider_option(...)`：

```rust
use laravel::ai;
use serde_json::json;

let audio = ai::audio("Breaking news from the studio.")
    .female()
    .provider("eleven")
    .provider_option(
        "eleven",
        "output_format",
        json!("mp3_44100_128"),
    )
    .provider_option(
        "eleven",
        "voice_settings",
        json!({ "stability": 0.6 }),
    )
    .await?;
```

OpenAI 和 ElevenLabs 默认返回 MP3 音频（`audio/mpeg`）。Gemini 返回原始 PCM 音频，Laravel 自动包装成标准 WAV 文件（`audio/wav`），以便浏览器和播放器可以直接播放。

<a name="storing-audio"></a>
### 保存音频

使用`.store(...)`或`.store_as(...)`将生成的音频存储在应用的[存储磁盘](filesystem.md)中。在等待写入指定磁盘（例如`public`或`s3`）之前链接`.disk(...)`：

```rust
use laravel::ai;

let audio = ai::audio("Thanks for subscribing.").female().await?;

let path = audio.store("announcements").await?;

let public_path = audio
    .store_as("announcements", "welcome.mp3")
    .disk("public")
    .await?;
```

<a name="transcriptions"></a>
## 语音转写

`ai::transcribe`助手使用`openai`、`gemini`、`eleven`或任何`OpenAiCompatible`服务商将语音音频转换为文本。例如，播客或会议工具可以接受上传的录音并直接使用`ai::transcribe`或通过将`.to_transcription()`链接到`UploadedFile`或`Attachment`来转写：

```rust
use laravel::prelude::*;

let transcript = input.recording.to_transcription().await?;

// transcript.text -> "Welcome to episode twelve..."
```

检查`transcript.usage`报告的 Token 计数和可选的音频持续时间（`transcript.usage.audio_seconds`）以及`transcript.provider`和`transcript.model`。

<a name="transcribing-audio"></a>
### 转写音频

将任意`Attachment`或`&UploadedFile`传递给`ai::transcribe`，包括存储中的文件、本地路径、原始字节或远程 URL。当你预先知道口语时，使用 ISO-639-1 语言代码链接`.language(...)`以提高准确性：

```rust
use laravel::ai::{self, Attachment};
use laravel::time::ToSpan;

let transcript = ai::transcribe(
    Attachment::from_storage("recordings/call.mp3"),
)
.language("en")
.timeout(60.seconds())
.await?;
```

使用`.provider(...)`和`.model(...)`覆盖服务商或模型，或者通过`ai::failover(["openai", "gemini"])`在服务商不可用时自动回退。

<a name="speaker-diarization"></a>
### 区分说话人

当录音包含多个声音时，链接`.diarize()`以接收带时间戳的片段，识别每个短语的发言者。迭代`transcript.segments`来读取每个`TranscriptionSegment`：

```rust
use laravel::ai::{self, Attachment};

let transcript = ai::transcribe(
    Attachment::from_storage("meetings/standup.mp3"),
)
.diarize()
.provider("gemini")
.await?;

for segment in &transcript.segments {
    println!(
        "[{:.1}s - {:.1}s] {}: {}",
        segment.start_seconds,
        segment.end_seconds,
        segment.speaker,
        segment.text,
    );
}
```

Gemini（`gemini-3.5-transcribe`）和 ElevenLabs（`scribe_v2`）在其默认模型上支持说话人区分。OpenAI 默认的`gpt-transcribe`模型不支持二值化，所以用 OpenAI 二值化时选择`gpt-4o-transcribe-diarize`：

```rust
let transcript = ai::transcribe(&input.recording)
    .diarize()
    .provider("openai")
    .model("gpt-4o-transcribe-diarize")
    .await?;
```

<a name="embeddings"></a>
## 向量嵌入

向量嵌入将文本、图像、音频和文档转换为密集的数字数组，以捕获语义含义，为语义搜索、推荐和检索增强生成 (RAG) 提供支持。你可以为单个输入或数千个块生成嵌入，自动缓存它们，将它们存储在 PostgreSQL 或 MariaDB 向量列中，并直接从模型或智能体中搜索它们。

<a name="generating-embeddings"></a>
### 生成嵌入向量

当你需要单个向量时，调用`ai::embed`并等待。返回的`EmbeddingResponse`持有`embedding`、`usage`、`provider`、`model`、`cached`标志，可以直接将`response.embedding`存储在[向量列](#querying-embeddings)中：

```rust
use laravel::ai;
use laravel::model::create;

use crate::models::Document;

let response = ai::embed("Napa Valley has great wine.").await?;

let document = create!(Document {
    title: "Napa Valley Guide",
    content: "Napa Valley has great wine.",
    embedding: response.embedding,
})
.await?;
```

当`laravel::prelude::*`在范围内时，你还可以直接将`.to_embedding()`链接到任何字符串、`UploadedFile`或`Attachment`上作为方便的快捷方式，并使用所有相同的构建器方法：

```rust
use laravel::prelude::*;

let response = "Napa Valley has great wine."
    .to_embedding()
    .dimensions(1536)
    .for_document()
    .cache()
    .await?;
```

<a name="embedding-multiple-inputs"></a>
#### 为多个输入生成嵌入向量

当你一次索引多个段落或文档时，将任何字符串迭代器传递给`ai::embeddings`。Laravel 将它们一起发送并返回`EmbeddingsResponse`，其`embeddings`字段与你输入的订单匹配：

```rust
use laravel::ai;

let response = ai::embeddings([
    "Napa Valley has great wine.",
    "Laravel is a Rust web framework.",
])
.dimensions(1536)
.provider("openai")
.model("text-embedding-3-small")
.await?;

for embedding in &response.embeddings {
    // Store each vector alongside its document...
}
```

如果范围内有`laravel::prelude::*`，你还可以直接在切片、数组或字符串的`Vec`上调用`.to_embeddings()`。

<a name="document-and-query-hints"></a>
#### 文档和查询提示

索引文章进行搜索时，在文章上调用`for_document`，在搜索词上调用`for_query`。Gemini 和 Amazon Nova 等模型使用此提示词来区分索引内容和搜索查询：

```rust
use laravel::ai;

let doc_embedding = ai::embed("Napa Valley has great wine.")
    .for_document()
    .await?;

let query_embedding = ai::embed("best wineries in Napa")
    .for_query()
    .await?;
```

如果你按主题对文章进行分组而不是搜索它们，你可以告诉 Gemini 你打算如何使用`purpose`的嵌入：

```rust
use laravel::ai::{self, EmbeddingPurpose};

let articles = ai::embeddings(["Growing wine grapes", "Choosing a vineyard"])
    .provider("gemini")
    .purpose(EmbeddingPurpose::Clustering)
    .await?;
```

<a name="per-request-embedding-options"></a>
#### 为单次请求指定服务商和选项

如果你的客户提供自己的 API 密钥，你可以为单个请求配置服务商。你还可以设置超时、HTTP 消息头和服务商选项：

```rust
use laravel::ai;
use laravel::config::ai::OpenAi;
use laravel::time::ToSpan;
use serde_json::json;

let response = ai::embed("Summarize quarterly revenue trends.")
    .provider(OpenAi::with_api_key("user-openai-key"))
    .timeout(30.seconds())
    .header("X-Tenant-Id", "acme")
    .provider_option("openai", "user", json!("user-42"))
    .await?;
```

<a name="openai-compatible-embedding-endpoints"></a>
#### 兼容 OpenAI 的接口

对于 OpenAI 兼容的端点（例如 LM Studio、vLLM、Mistral 或 OpenRouter），请在`src/app.rs`中的`OpenAiCompatible`上配置`embedding_model`。如果你未设置`embedding_dimensions`并省略`.dimensions(..)`，则 Laravel 将省略`dimensions`参数，因此端点将使用模型的原始尺寸：

```rust
use laravel::config::ai::{Ai, OpenAiCompatible};

.with_config(|config, env| {
    let mut ai = Ai::from_env(env);

    ai.add_provider(
        "local",
        OpenAiCompatible::new("http://localhost:1234/v1")
            .embedding_model("text-embedding-qwen3-embedding-0.6b")
            .embedding_dimensions(1024),
    );

    config.set(ai);
})
```

> [!NOTE]
> Anthropic 不提供嵌入端点，因此即使`AI_PROVIDER`为`anthropic`，`AI_EMBEDDINGS_PROVIDER`默认为`laravel-cloud`。将`AI_EMBEDDINGS_PROVIDER`设置为`laravel-cloud`、`openai`、`gemini`、`ollama`或`.env`中的其他支持嵌入的服务商。

<a name="multimodal-embeddings"></a>
### 多模态嵌入

多模态嵌入让你可以使用纯文本搜索照片、音频和视频，即使文件没有标题或转写文本也是如此。Laravel Cloud（默认使用`amazon/nova-2-multimodal-embeddings`）和 Gemini（`gemini-embedding-2`）都支持多模态嵌入。

例如，你可以将存储中的照片嵌入为[附件](#attachments)，将其向量存储在数据库中，然后使用纯文本搜索照片：

```rust
use laravel::ai::{self, Attachment};
use laravel::model::create;

use crate::models::Photo;

// Embed and store a photo...
let response = ai::embed(Attachment::from_storage("vineyard.jpg"))
    .for_document()
    .await?;

let photo = create!(Photo {
    path: "vineyard.jpg",
    embedding: response.embedding,
})
.await?;

// Later, find matching photos using plain text...
let photos = Photo::query()
    .similar_to(Photo::embedding, "Grapevines at sunset", 0.5)
    .limit(10)
    .get()
    .await?;
```

你还可以通过为每个附件链接`input`来在单个批次中混合文本和媒体文件。Laravel 按照你提供的顺序为每个项目返回一个单独的向量：

```rust
let batch = ai::embeddings(["A vineyard at sunset."])
    .input(Attachment::from_storage("vineyard.jpg"))
    .input(Attachment::from_path("resources/interview.wav"))
    .input(Attachment::from_path("resources/tour.mp4"))
    .provider("laravel-cloud")
    .await?;

for embedding in &batch.embeddings {
    // Store each vector alongside its item...
}
```

Gemini 的`gemini-embedding-2`模型也支持 PDF，并且可以使用`EmbeddingInput::multimodal`将照片及其标题组合成单个向量：

```rust
use laravel::ai::EmbeddingInput;

let joint = ai::embed(EmbeddingInput::multimodal(
    "A vineyard at sunset.",
    [Attachment::from_storage("vineyard.jpg")],
))
.provider("gemini")
.await?;
```

请求运行时会读取本地和存储的文件，当启用[embedding caching](#caching-embeddings)时，它们的内容会哈希到缓存键中。

> [!NOTE]
> 在 Laravel Cloud 上，从字节、本地路径或存储磁盘而不是远程 URL 传递附件，将音频和视频片段保持在 30 秒或以下，如果批量编码文件超过 10 MiB，则使用[smaller batches](#batching-and-streaming)。

<a name="querying-embeddings"></a>
### 查询嵌入向量

你可以将嵌入存储在 PostgreSQL 上的[向量列](schema.md#vector-columns)或 MariaDB 11.7 及更高版本中。如果你使用 PostgreSQL，请在你的服务器上安装`pgvector`。然后，在创建表之前启用[迁移](migrations.md)中的扩展。MariaDB 支持不带扩展名的向量。

列的尺寸必须与模型返回的向量匹配。例如，OpenAI 的`text-embedding-3-small`默认返回 1,536 维：

```rust
use laravel::db::{Driver, Transaction};

pub async fn migrate(tx: &mut Transaction<'_>) -> laravel::Result<()> {
    if tx.driver() == Driver::Postgres {
        tx.schema().ensure_vector_extension().await?;
    }

    tx.schema()
        .create("documents", |table| {
            table.id();
            table.string("title");
            table.text("content");
            table.boolean("published").default(false);
            table.vector("embedding", 1536).index();
            table.timestamps();
        })
        .await
}
```

将[模型](models.md)上的列声明为`laravel::db::Vector`：

```rust
use laravel::db::Vector;
use laravel::model::model;

#[model]
pub struct Document {
    pub id: i64,
    pub title: String,
    pub content: String,
    pub published: bool,
    pub embedding: Vector,
}
```

插入带有[query builder](queries.md)的文档时，将其文本传递给`db::vector`。Laravel 在插入行之前生成嵌入。如果你已经生成了嵌入，则可以将`response.embedding`直接传递给`values!`：

```rust
use laravel::db::{self, values};

db::table("documents")
    .insert(values! {
        title: "Napa Valley Guide",
        content: "Napa Valley has great wine.",
        published: true,
        embedding: db::vector("Napa Valley has great wine."),
    })
    .await?;
```

当你将字符串传递给`similar_to`或`cosine_distance`时，Laravel 会为你生成并缓存查询嵌入：

```rust
use crate::models::Document;

let documents = Document::query()
    .similar_to(Document::embedding, "best wineries in Napa Valley", 0.4)
    .limit(10)
    .get()
    .await?;
```

你还可以将`Embedding`、`EmbeddingResponse`、`db::Vector`或`&[f32]`传递给任一方法。要检索每个标题旁边的距离，请使用查询构造器。Laravel 仅嵌入搜索词一次，即使查询使用距离三次：

```rust
use laravel::db;

use crate::models::Document;

let distance = Document::embedding.cosine_distance("best wineries in Napa Valley");

let documents: Vec<(String, f64)> = db::table("documents")
    .select(("title", distance.clone().alias("distance")))
    .filter(distance.clone().le(0.3))
    .order_by(distance)
    .limit(10)
    .get()
    .await?;
```

<a name="similarity-search-tool"></a>
### 相似度搜索工具

因为让智能体通过相似度搜索数据库表是一种常见的需求，所以 Laravel 包含一个内置的`tools::similarity_search`工具，因此你不必自己编写自定义查询工具。将模型的向量列传递给`tools::similarity_search`，工具将剥离向量列的匹配记录返回给智能体。使用`query`限制智能体可以读取哪些记录，例如将结果限制为已发表的文章：

```rust
use laravel::ai::{self, Agent, Tools, tools};

use crate::models::Document;

pub struct DocsAgent;

#[ai::agent(model = "claude-sonnet-5-5")]
impl Agent for DocsAgent {
    fn instructions(&self) -> String {
        "Answer questions using the documentation search tool.".into()
    }

    fn tools(&self) -> Tools<Self> {
        ai::tools![
            tools::similarity_search(Document::embedding)
                .min_similarity(0.5)
                .limit(10)
                .query(|q| q.filter(Document::published.eq(true)))
                .description("Search published documentation articles."),
        ]
    }
}
```

如果你想选择智能体接收哪些字段，请将闭包传递给`tools::similarity_search_using`。例如，推荐文章的工具可能只需要返回其标题：

```rust
use laravel::ai::{self, tools};

use crate::models::Document;

let search = tools::similarity_search_using(
    "search_docs",
    "Find published articles to recommend.",
    |query| async move {
        Document::query()
            .filter(Document::published.eq(true))
            .similar_to(Document::embedding, query, 0.5)
            .limit(5)
            .pluck(Document::title)
            .await
    },
);

let reply = ai::agent("Answer questions about our docs.")
    .tool(search)
    .prompt("Which articles cover Redis configuration?")
    .await?;
```

<a name="caching-embeddings"></a>
### 缓存嵌入向量

重复嵌入相同的查询或未更改的段落会浪费延迟和 API 支出。你可以通过`.env`中的环境变量启用全局嵌入缓存：

```ini
AI_EMBEDDINGS_CACHE=true
AI_EMBEDDINGS_CACHE_STORE=redis
AI_EMBEDDINGS_CACHE_INDIVIDUALLY=true
```

启用缓存后，默认情况下嵌入会在从服务商、模型、维度、用途、服务商选项和输入内容派生的密钥下存储 30 天（不包括每个请求的 HTTP 消息头）。使用`AI_EMBEDDINGS_CACHE_INDIVIDUALLY=true`（默认值），批次中的每个输入都缓存在自己的密钥下：如果批次包含你已经嵌入的输入，Laravel 在一次往返中从缓存加载这些命中，仅向服务商请求缓存未命中，并将最终向量缝合回原始顺序。

你还可以为单次调用启用缓存，选择自定义 TTL 或缓存存储，或者在全局缓存打开时选择退出：

```rust
use laravel::ai;
use laravel::time::ToSpan;

// Cache with the default 30-day TTL...
let cached = ai::embeddings(["Napa Valley has great wine."])
    .cache()
    .await?;

// Cache for a custom duration on a specific cache store...
let query = ai::embed("best wineries in Napa Valley")
    .cache_for(1.hour())
    .cache_store("redis")
    .await?;

// Bypass caching when global caching is enabled...
let fresh = ai::embed("live breaking update")
    .without_cache()
    .await?;
```

<a name="batching-and-streaming"></a>
### 批处理与流式传输

当你一次生成数百或数千个嵌入时，例如在[排队任务](queues.md)或控制台命令中回填表格时，Laravel 会自动拆分大批量，以保持在每个服务商的每个请求限制之内（Laravel Cloud 上有 96 个输入，Gemini 上有 100 个输入，OpenAI 上有 2,048 个输入）。你还可以链接`batch`和`concurrency`以并行发送较小的块，同时保持返回的向量保持原始顺序：

```rust
use laravel::ai;

let response = ai::embeddings(document_chunks)
    .batch(256)
    .concurrency(4)
    .await?;
```

Laravel 默认情况下还会对单个批次内的相同输入进行重复数据删除，将每个唯一输入嵌入一次并将向量扇出到每个匹配位置。如果你希望逐字发送每个元素，请通过`.deduplicate(false)`。

当索引大型数据集时，你可以调用`stream`在每个批次完成后立即对其进行持久化，而不是等待每个块完成。由于并发批次可能会无序完成，因此每个`EmbeddingBatch`都包含其第一个输入的`offset`，因此你可以将每个向量匹配回其原始模型：

```rust
use futures_util::StreamExt;
use laravel::ai;
use laravel::model::update;

use crate::models::Document;

let mut documents = Document::query().get().await?;

let contents: Vec<String> = documents
    .iter()
    .map(|doc| doc.content.clone())
    .collect();

let mut stream = ai::embeddings(contents)
    .batch(256)
    .concurrency(4)
    .stream();

while let Some(chunk) = stream.next().await {
    let chunk = chunk?;

    for (index, embedding) in chunk.embeddings.into_iter().enumerate() {
        let document = &mut documents[chunk.offset + index];

        update!(document { embedding }).await?;
    }
}
```

由于`Embedding`、`EmbeddingResponse`和`EmbeddingsResponse`实现`Serialize`和`Deserialize`，你还可以直接从持久的[工作流](workflows.md)步骤返回嵌入，因此重试永远不会重新计费已完成的嵌入工作。

<a name="classification"></a>
## 分类

当你的应用需要快速路由、垃圾邮件过滤、审核或分类决策时，提示词聊天模型和解析散文会增加延迟和脆弱性。分类模型根据键入的问题评估文本、结构化 JSON 或图像，并直接返回校准概率。

Laravel 默认通过`laravel-cloud`（`cloudflare/clef-2`）路由分类调用，也支持 TypeSafe（`jev-1.14.0`）和 GoogleGemini（`gemini-decision-2`）。

<a name="yes-no-decisions"></a>
### 是非判断

要询问有关文本、文件上传或附件的是/否问题，请拨打`ai::classify`转`.decide(...)`。等待返回一个直接解引用到`BooleanAnswer`的`ClassificationResponse<BooleanAnswer>`，为你提供`probability`、`is_true()`、`is_false()`、`is_true_above(threshold)`、`is_false_above(threshold)`和`is_confident(threshold)`：

```rust
use laravel::ai;

let spam = ai::classify(&comment.body)
    .decide("Is this comment spam?")
    .await?;

if spam.is_true_above(0.85) {
    // Hold the comment for moderation...
}
```

当`laravel::prelude::*`在范围内时，你还可以将`.decide(...)`直接链接到任何字符串、`UploadedFile`或`Attachment`上。等待返回一个简单的`bool`（默认使用`0.5`阈值），你可以用`.threshold(...)`收紧阈值，用`.if_true(...)`和`.if_false(...)`明确标准，或者在等待检查完整的`BooleanAnswer`之前调用`.answer()`：

```rust
use laravel::prelude::*;

if comment.body
    .decide("Is this comment spam?")
    .threshold(0.85)
    .await?
{
    // Hold the comment for moderation...
}
```

<a name="choosing-an-option"></a>
### 选择选项

要将输入分类为多个类别之一，请在`ai::classify`上调用`.choose(...)`。等待返回一个取消引用`ChoiceAnswer<String>`的`ClassificationResponse<ChoiceAnswer<String>>`，暴露获胜的`choice`，它的`probability`，`confidence`，`is_confident(threshold)`和`probability_of(key)`：

```rust
use laravel::ai;

let team = ai::classify(&ticket.body)
    .choose("Which team should handle this?", [
        "billing",
        "shipping",
        "technical",
    ])
    .await?;

// team.choice                    -> "shipping"
// team.probability               -> 0.94
// team.probability_of("billing") -> Some(0.04)
```

当`laravel::prelude::*`在范围内时，你还可以直接将`.decide(question, input)`链接到数组、切片或`Vec`字符串、`(key, description)`对或`#[derive(ai::Choice)]`枚举，以直接取回获胜项目：

```rust
use laravel::prelude::*;

let team = ["billing", "shipping", "technical"]
    .decide("Which team should handle this?", &ticket.body)
    .await?;
```

对于模型或自定义结构，链接`.by(...)`以提供每个项目的标签，也可以选择链接`.describe(...)`以给模型提供额外的条件。等待返回对切片中获胜项目的引用：

```rust
use laravel::prelude::*;

let department = departments
    .decide("Which department should handle this?", &ticket.body)
    .by(|d| &d.name)
    .describe(|d| &d.description)
    .await?;
```

如果你想显式处理低置信度结果，请在等待之前链接`.threshold(...)`。当获胜选项的概率低于你的阈值时，返回类型变为`Option<...>`并解析为`None`：

```rust
let team = ["billing", "shipping", "technical"]
    .decide("Which team should handle this?", &ticket.body)
    .threshold(0.8)
    .await?;

if let Some(team) = team {
    // Assign the ticket to the chosen team...
}
```

在等待任何收集决定之前调用`.answer()`来检查完整的`ChoiceAnswer<String>`概率分布。

<a name="rating-on-a-scale"></a>
### 按量表评分

要按照有序等级对输入进行评分，请使用标记级别或类似`5usize`的计数（创建编号级别`"1"`至`"5"`）对`ai::classify`调用`.rate(...)`。等待返回一个取消引用`ScoreAnswer`的`ClassificationResponse<ScoreAnswer>`。`score`字段是沿着你的有序级别的概率加权位置（因此它可能落在两个级别之间），`normalized()`将其缩放为`0.0..=1.0`，`top_level()`/`top_label()`返回最可能的级别：

```rust
use laravel::ai;

let clarity = ai::classify(&draft.body)
    .rate("How clear are the instructions?", [
        "Unclear",
        "Adequate",
        "Crystal clear",
    ])
    .await?;

// clarity.score        -> 1.24 (probability-weighted position across levels 0..=2)
// clarity.top_level()  -> Some(1)
// clarity.top_label()  -> Some("Adequate")
// clarity.normalized() -> 0.62 (score as a fraction of the highest level)

if !clarity.meets_normalized(0.7) {
    // Flag the draft for editing...
}
```

<a name="asking-multiple-questions"></a>
### 同时提出多个问题

当你想要针对一个请求中的相同输入评估多个条件时，请将`.boolean`、`.choice`和`.score`问题链接到`ai::classify`。所有问题一起评估并以`ClassificationResponse`返回，其中`.boolean(key)`、`.choice(key)`和`.score(key)`返回与上面所示相同的`BooleanAnswer`、`ChoiceAnswer<String>`和`ScoreAnswer`类型：

```rust
use laravel::ai;

let response = ai::classify(&ticket.body)
    .boolean("is_urgent", "Does this message convey urgency?")
    .choice("department", "Which team should handle this?", [
        ("billing", "Payments, invoicing, and refunds"),
        ("shipping", "Damaged, missing, or delayed deliveries"),
        ("technical", "Bugs, outages, and API errors"),
    ])
    .score("frustration", "How frustrated is the customer?", [
        "Calm, stating facts",
        "Frustrated but civil",
        "Very angry",
    ])
    .await?;

if response.boolean("is_urgent")?.is_true_above(0.8) {
    // Escalate immediately...
}

let department = response.choice("department")?;
let frustration = response.score("frustration")?;
```

如果你的选择选项不需要描述，请直接传递选项键，并传递`5usize`到`.score`这样的计数来创建编号级别（`"1"`到`"5"`）：

```rust
let response = ai::classify(&draft.body)
    .choice("format", "What kind of article is this?", [
        "tutorial",
        "announcement",
        "opinion",
    ])
    .score("actionability", "How actionable are the steps?", 5usize)
    .await?;
```

如果你从数据库或配置动态构建问题，请使用`BooleanQuestion`、`ChoiceQuestion`和`ScoreQuestion`将`(key, Question)`对的任何迭代器传递给`.questions(...)`。

<a name="typed-classification-structs"></a>
### 带类型的分类结构体

当你在处理函数或任务中对同一域对象进行分类时，手动查找字符串键会留下拼写错误的空间。在枚举上派生`ai::Choice`，在结构上派生`ai::Classify`，以便每个字段的文档注释（或`#[ask("...")]`属性）成为其问题，编译器检查每个字段并匹配 arm：

```rust
use laravel::ai::{Choice, ChoiceAnswer, Classify, ScoreAnswer};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Choice)]
pub enum Department {
    Billing,
    Shipping,
    TechnicalSupport,
}

#[derive(Debug, Classify)]
pub struct TicketTriage {
    /// Does this message convey urgency?
    #[classify(threshold = 0.8)]
    pub is_urgent: bool,

    /// Which team should handle this ticket?
    pub department: ChoiceAnswer<Department>,

    /// How frustrated is the customer?
    #[classify(levels = ["Calm", "Frustrated", "Very angry"])]
    pub frustration: ScoreAnswer,
}
```

拨打`TicketTriage::classify(&ticket.body)`（或`ai::classify_as::<TicketTriage>(&ticket.body)`）。返回的`ClassificationResponse<TicketTriage>`取消引用`TicketTriage`，因此你可以在枚举上进行匹配并直接检查概率：

```rust
let triage = TicketTriage::classify(&ticket.body).await?;

match triage.department.choice {
    Department::Shipping if triage.is_urgent => {
        // Page the fulfillment team...
    }
    Department::Billing => {
        // Route to billing...
    }
    _ => {
        // Add to the standard queue...
    }
}
```

枚举变体名称转换为`snake_case`线键（`TechnicalSupport`变为`"technical_support"`），并且`#[choice(rename = "...")]`覆盖变体的键。在`#[derive(Classify)]`结构上，当你只需要获胜变体时，你还可以使用裸露的`Department`字段，用`#[classify(key = "...")]`覆盖问题的线键，或者用`#[classify(true_description = "...", false_description = "...")]`提供显式布尔标准。

要在不定义包装结构的情况下针对`#[derive(Choice)]`枚举提出单选题，请调用`Department::decide`：

```rust
let department = Department::decide(
    "Which department should handle this?",
    &ticket.body,
)
.await?;
```

在`Department::decide(...)`上连锁`.threshold(0.8)`返回`Option<Department>`，或调用`.answer()`（或`ai::classify(&ticket.body).choose_enum::<Department>(...)`）检查完整的`ChoiceAnswer<Department>`。

<a name="multimodal-and-structured-inputs"></a>
### 多模态与结构化输入

分类模型可以评估结构化 JSON 记录和媒体附件以及纯文本。将`serde_json::Value`传递给`ai::classify`，或链`.context(&value)`将任何`Serialize`结构附加到文本输入，并链`.attach(...)`以包含图像或文档：

```rust
use laravel::ai::{self, Attachment};
use serde_json::json;

let review = ai::classify(&listing.description)
    .context(&json!({
        "price": listing.price,
        "seller_verified": seller.verified,
    }))
    .attach(Attachment::from_storage(&listing.photo_path))
    .boolean("matches_photo", "Does the photo match the item description?")
    .boolean("policy_violation", "Does the listing violate marketplace rules?")
    .await?;
```

CloudflareClef 2 和 TypeSafeJev 每个请求最多接受 32 个图像附件。Clef 2 接受 PNG、JPEG 和 WebP 图像，并且需要文本或结构化数据。Google Gemini 的决策模型接受图像、音频、视频和 PDF 附件。

<a name="classification-providers-and-failover"></a>
### 分类服务商与故障转移

使用`.provider(...)`和`.model(...)`覆盖任何分类调用中的服务商或模型，或者传递`ai::failover([...])`以在服务商受到速率限制或不可用时自动回退：

```rust
use laravel::ai;
use laravel::config::ai::TypeSafe;
use laravel::time::ToSpan;

let response = ai::classify(&ticket.body)
    .decide("Is this an active outage?")
    .provider(ai::failover(["laravel-cloud", "gemini"]))
    .timeout(5.seconds())
    .await?;

let direct = ai::classify(&ticket.body)
    .decide("Is this an active outage?")
    .provider(TypeSafe::with_api_key(user.typesafe_key()))
    .await?;
```

<a name="events-and-tracing"></a>
## 事件与链路追踪

Laravel 在每个 AI 调用中调度`laravel::ai::events`中输入的[事件](events.md)，这样你就可以记录使用情况、计费 Token 或故障转移警报，而无需在每次调用中添加中间件：

- `AgentPrompted`：Agent 运行结束时调度，携带步数、总计`Usage`、`StoppedBy`。
- `StepCompleted`和`StepFailed`：在每个服务商步骤成功或失败后调度。
- `ToolInvoked`和`ToolFailed`：每个工具完成后调度。
- `ToolApprovalRequested`：每当运行暂停等待批准时调度。
- `AgentFailedOver`：当故障转移服务商在文本生成期间从一个目标切换到下一个目标时调度。
- `GeneratingImage`、`ImageGenerated`、`ImageFailed`：在图像生成过程中调度，携带`provider`、`model`、`image_count`、`ImageUsage`。
- `GeneratingAudio`、`AudioGenerated`、`AudioFailed`：在音频生成周围调度，携带`provider`、`model`、`mime_type`、`byte_len`、`Usage`。
- `GeneratingTranscription`、`TranscriptionGenerated`、`TranscriptionFailed`：调度在转写周围，携带`provider`、`model`、`segment_count`、`TranscriptionUsage`。
- `GeneratingEmbeddings`、`EmbeddingsGenerated`、`EmbeddingsFailed`：在嵌入生成周围调度，携带输入计数、维度、`Usage`、`cache_hits`、`cache_misses`。
- `Classifying`、`Classified`、`ClassificationFailed`：在分类周围调度，携带`provider`、`model`、`question_count`、`Usage`。

每次运行还会发出标有 OpenTelemetry 语义属性（`gen_ai.agent.name`、`gen_ai.system`、`gen_ai.request.model`、`gen_ai.tool.name`和`gen_ai.embeddings.dimension.count`）的`tracing`个跨度（`ai.prompt`、`ai.step`、`ai.tool`、`laravel.ai.image`、`laravel.ai.audio`、`laravel.ai.transcribe`、`ai.embed`和`laravel.ai.classify`）。要导出它们，请查看[追踪指南](tracing.md)。

<a name="testing"></a>
## 测试

<a name="testing-agents"></a>
### 测试智能体

在测试中调用`MyAgent::fake()`，用确定性回复替换对该智能体的真实服务商调用，并检查你的应用提示词的内容。多个类型的智能体模拟可以在同一个测试中处于活动状态，并且每个智能体都保持活动状态，直到其戒备消失。

对于简单的提示词，将`.reply(...)`与固定回复（字符串或智能体的结构化`Output`类型）链接起来，或`.reply_with(...)`根据传入的提示词动态计算回复：

```rust
use laravel::ai::Agent;
use laravel::testing::prelude::*;
use serde_json::json;

use crate::ai::agents::SupportAgent;

#[laravel::test]
async fn support_endpoint_prompts_the_agent(app: Application) {
    let fake = SupportAgent::fake()
        .reply("Your subscription renews on the 1st of each month.")
        .prevent_stray_prompts();

    app.post("/support/ask")
        .json(json!({ "question": "When does my subscription renew?" }))
        .await
        .assert_ok();

    fake.assert_prompted(|prompt| prompt.text().contains("subscription"));
    fake.assert_prompted_times(1);
}
```

调用`.prevent_stray_prompts()`会失败任何没有脚本回复的提示词，确保你的测试套件永远不会意外到达实时 AI 服务商。你还可以断言智能体从未用`fake.assert_not_prompted()`调用。

要根据你的应用发送的内容动态计算回复，请将闭包传递给`.reply_with(...)`：

```rust
let fake = SupportAgent::fake().reply_with(|prompt| {
    if prompt.text().contains("refund") {
        "Please contact billing for refunds.".into()
    } else {
        "How can I help?".into()
    }
});
```

<a name="scripting-multi-step-tool-runs"></a>
#### 预设多步工具调用

当智能体使用工具时，单个提示词跨越多个步骤：在第一步，模型要求调用工具，Laravel 执行真正的`#[ai::tool]`函数并反馈其结果，下一步，模型产生最终答案。

使用`.script([...])`和`Reply`构建器按顺序编写每个步骤的脚本：

- `Reply::call(tool_name, arguments)`使虚假请求成为该步骤中的单个工具调用，导致 Laravel 使用这些 JSON 参数运行实际的工具函数。
- `Reply::calls(vec![(name, args), ...])`请求单步调用多个并行工具。
- `Reply::text("...")`返回最终的纯文本回复并结束循环。
- `Reply::output(value)`返回序列化的[结构化输出](#structured-output)值并结束循环。

```rust
use laravel::ai::{Agent, Reply};
use laravel::testing::prelude::*;
use serde_json::json;

use crate::ai::agents::SupportAgent;

#[laravel::test]
async fn support_agent_looks_up_orders(app: Application) {
    let fake = SupportAgent::fake()
        .script([
            Reply::call("lookup_order", json!({ "order_id": 42 })),
            Reply::text("Order #42 is out for delivery."),
        ])
        .prevent_stray_prompts();

    app.post("/support/ask")
        .json(json!({ "question": "Where is order #42?" }))
        .await
        .assert_ok();

    fake.assert_prompted(|prompt| prompt.text().contains("#42"));
    fake.assert_tool_called("lookup_order");
}
```

对于具有结构化输出的智能体，以`Reply::output(...)`结束脚本：

```rust
let fake = TriageAgent::fake().script([
    Reply::call("lookup_order", json!({ "order_id": 42 })),
    Reply::output(TicketTriage {
        summary: "Customer asked about order #42.".into(),
        confidence: 95,
        assignee: Some("shipping".into()),
    }),
]);
```

<a name="faking-all-agents"></a>
#### 模拟所有智能体

当测试需要一个模拟覆盖多个智能体（或一次性`ai::prompt`调用）时，调用`ai::fake()`并将每个智能体的类型传递给`.reply::<MyAgent>(...)`，`.script::<MyAgent>([...])`和`.assert_prompted::<MyAgent>(...)`：

```rust
use laravel::ai::{self, Agent};
use laravel::testing::prelude::*;

let fake = ai::fake()
    .reply::<SupportAgent>("I've checked your order.")
    .reply::<BillingSpecialist>("No duplicate charges found.")
    .prevent_stray_prompts();

// Run code that invokes one or both agents...

fake.assert_prompted::<SupportAgent>(|prompt| prompt.text().contains("order"));
```

你还可以用`fake.assert_nothing_prompted()`断言根本没有提示词任何智能体。

<a name="testing-images"></a>
### 测试图像生成

在测试中调用`ai::fake_images()`拦截`ai::image`调用。默认情况下，每次调用都会返回一个有效的 1x1 PNG 图像，因此存储或转发字节的处理函数可以继续工作，而无需命中实时服务商：

```rust
use laravel::ai;
use laravel::testing::prelude::*;
use serde_json::json;

#[laravel::test]
async fn generating_a_post_cover_stores_the_image(app: Application) {
    let fake = ai::fake_images();

    app.post("/posts/42/cover")
        .json(json!({ "prompt": "A sunrise over coastal cliffs" }))
        .await
        .assert_ok();

    fake.assert_generated(|req| req.contains("sunrise") && req.is_landscape());
    fake.assert_generated_times(1);
    fake.assert_not_generated(|req| req.contains("night"));
}
```

传递给`assert_generated`的闭包接收`&RecordedImage`，暴露`prompt`、`size`、`quality`、`attachments`、`mask`、`provider`和`model`，以及`contains(...)`、`is_square()`、`is_landscape()`和`is_portrait()`。

当测试需要特定的图像字节或想要拒绝意外调用时，队列回复`.reply(...)`、`.reply_images(...)`或`.reply_with(...)`，并链`.prevent_stray_images()`：

```rust
let fake = ai::fake_images()
    .reply(b"fake-png-bytes")
    .prevent_stray_images();
```

你还可以断言`fake.assert_nothing_generated()`没有生成图像。

<a name="testing-audio"></a>
### 测试音频生成

在测试中调用`ai::fake_audio()`拦截`ai::audio`调用。默认情况下，每次调用都会返回占位符`audio/mpeg`字节，因此存储或返回音频的处理函数无需访问实时服务商即可工作：

```rust
use laravel::ai;
use laravel::testing::prelude::*;
use serde_json::json;

#[laravel::test]
async fn narrating_an_article_generates_audio(app: Application) {
    let fake = ai::fake_audio();

    app.post("/articles/7/narrate")
        .json(json!({ "voice": "female" }))
        .await
        .assert_ok();

    fake.assert_generated(|req| req.contains("Laravel") && req.is_female());
    fake.assert_generated_times(1);
}
```

传递给`assert_generated`的闭包接收`&RecordedAudio`，暴露`text`、`voice`、`instructions`、`provider`和`model`，以及`contains(...)`、`is_female()`和`is_male()`。

当测试需要特定的音频字节或想要拒绝意外调用时，队列回复`.reply(...)`、`.reply_with_mime(...)`或`.reply_with(...)`，并链`.prevent_stray_audio()`：

```rust
let fake = ai::fake_audio()
    .reply(b"fake-mp3-bytes")
    .prevent_stray_audio();
```

你还可以用`fake.assert_nothing_generated()`断言没有生成音频，或者用`fake.assert_not_generated(...)`检查是否没有调用与谓词匹配。

<a name="testing-transcriptions"></a>
### 测试语音转写

在测试中调用`ai::fake_transcriptions()`拦截`ai::transcribe`调用。默认情况下，每次调用都会返回占位符转写文本，因此你的测试永远不会到达实时服务商：

```rust
use laravel::ai;
use laravel::http::client::Attachment;
use laravel::testing::prelude::*;

#[laravel::test]
async fn uploading_a_voice_note_transcribes_the_audio(app: Application) {
    let fake = ai::fake_transcriptions();

    app.post("/voice-notes")
        .attach(
            "recording",
            Attachment::from_data(b"RIFF....WAVE".as_slice(), "note.wav"),
        )
        .await
        .assert_created();

    fake.assert_generated(|req| {
        req.language.as_deref() == Some("en") && req.is_diarized()
    });
    fake.assert_generated_times(1);
}
```

传递给`assert_generated`的闭包接收`&RecordedTranscription`，暴露`audio`、`language`、`diarized`（或`is_diarized()`）、`provider`和`model`。

当测试需要特定的转写文本、明确的说话者片段或严格的调用匹配时，请使用`.reply(...)`、`.reply_segments(...)`或`.reply_with(...)`以及链`.prevent_stray_transcriptions()`：

```rust
use laravel::ai::{self, TranscriptionSegment};

let fake = ai::fake_transcriptions()
    .reply_segments(
        "Ship the release tomorrow.",
        [TranscriptionSegment::new(
            "Ship the release tomorrow.",
            "Speaker 1",
            0.0,
            2.4,
        )],
    )
    .prevent_stray_transcriptions();
```

你还可以断言没有转写与`fake.assert_nothing_generated()`一起运行，或者验证没有调用与`fake.assert_not_generated(...)`的条件匹配。

<a name="testing-embeddings"></a>
### 测试向量嵌入

调用`ai::fake_embeddings()`拦截测试中的`ai::embed`、`ai::embeddings`和`similar_to`调用。模拟的返回与请求的维度匹配的确定性向量，并使用自己的内存缓存，直到防护措施消失，因此你的测试永远不会到达实时服务商：

```rust
use laravel::ai;
use laravel::testing::prelude::*;
use serde_json::json;

#[laravel::test]
async fn publishing_an_article_generates_an_embedding(app: Application) {
    let fake = ai::fake_embeddings();

    app.post("/articles")
        .json(json!({
            "title": "Napa Valley Guide",
            "content": "Napa Valley has great wine.",
        }))
        .await
        .assert_created();

    fake.assert_generated(|req| {
        req.contains("Napa Valley") && req.dimensions == Some(1536)
    });

    fake.assert_generated_times(1);
    fake.assert_not_generated(|req| req.contains("Other"));
}
```

传递给`assert_generated`的闭包接收`&RecordedEmbedding`，暴露`inputs`、`dimensions`、`purpose`、`provider`和`model`，以及`contains(...)`和`texts()`。你还可以使用`fake.assert_nothing_generated()`断言根本没有生成任何嵌入。

<a name="testing-classification"></a>
### 测试分类

调用`ai::fake_classification()`来拦截测试中的分类调用。对于单问题调用（`.decide`、`.choose`、`.choose_enum`以及集合或枚举决策），将`bool`、`f64`概率、选择键（`"shipping"`或`("shipping", 0.4)`）或`#[derive(ai::Choice)]`枚举变量直接传递给`.reply(...)`：

```rust
use laravel::ai;
use laravel::testing::prelude::*;
use serde_json::json;

#[laravel::test]
async fn spam_comments_are_held_for_moderation(app: Application) {
    let fake = ai::fake_classification().reply(true);

    app.post("/comments")
        .json(json!({ "body": "Free crypto giveaway, click now!" }))
        .await
        .assert_created();

    fake.assert_classified(|req| req.contains("Free crypto"));
    fake.assert_classified_times(1);
}
```

你还可以在`.reply_with(...)`中动态计算单个问题的回复，返回任何相同的简写值：

```rust
let fake = ai::fake_classification()
    .reply_with(|req| req.contains("Free crypto"));
```

传递给`assert_classified`的闭包接收`&RecordedClassification`，暴露`input`、`questions`、`provider`和`model`，以及`contains(...)`、`has_question(...)`和`question(...)`。

当调用询问多个问题（或使用`#[derive(Classify)]`结构体）时，将`.boolean(...)`、`.choice(...)`和`.score(...)`链接到`ClassificationReply`上，用`.reply_with(...)`动态计算回复，并用`.prevent_stray_classifications()`拒绝意外调用：

```rust
use laravel::ai::{self, ClassificationReply};

#[laravel::test]
async fn urgent_tickets_are_escalated(app: Application) {
    let fake = ai::fake_classification()
        .reply(
            ClassificationReply::new()
                .boolean("is_urgent", 0.94)
                .choice("department", "shipping", 0.91)
                .score("frustration", 1.85, [0.05, 0.10, 0.85]),
        )
        .prevent_stray_classifications();

    app.post("/tickets")
        .json(json!({
            "body": "My order arrived shattered and I need a replacement today.",
        }))
        .await
        .assert_created();

    fake.assert_classified(|req| {
        req.contains("shattered") && req.has_question("is_urgent")
    });

    fake.assert_classified_times(1);
}
```

如果没有预设回复，模拟对象将返回与每个问题类型匹配的中性默认值，并且你可以断言没有使用`fake.assert_nothing_classified()`运行分类调用。
