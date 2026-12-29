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
        - [检查响应](#inspecting-the-response)
        - [Token 用量与执行步骤](#token-usage-and-steps)
        - [从处理函数返回响应](#returning-responses-from-handlers)
    - [提示词缓存](#prompt-caching)
- [流式传输](#streaming)
    - [HTTP 流](#http-streams)
    - [在 Go 中消费流](#consuming-streams-in-go)
    - [广播流式内容](#broadcasting-streams)
- [保存对话](#storing-conversations)
    - [管理对话](#managing-conversations)
    - [已保存对话中的附件](#attachments-in-stored-conversations)
    - [限制加载的消息数量](#limiting-loaded-messages)
    - [清理旧对话](#pruning-old-conversations)
    - [附加元数据](#attaching-metadata)
    - [数据库表](#database-tables)
- [结构化输出](#structured-output)
    - [临时指定输出结构](#ad-hoc-structured-output)
    - [枚举与字段说明](#enums-and-field-descriptions)
    - [验证模型输出](#validating-model-output)
- [工具](#tools)
    - [定义工具](#defining-tools)
        - [访问服务和数据库](#accessing-services-and-the-database)
        - [工具上下文](#tool-context)
    - [并发与错误处理](#concurrency-and-errors)
    - [子智能体](#sub-agents)
    - [动态工具与服务商内置工具](#dynamic-and-provider-tools)
        - [动态工具](#dynamic-tools)
        - [服务商内置工具](#provider-tools)
    - [工具选择与调用修复](#tool-choice-and-repair)
- [控制多步执行](#controlling-the-step-loop)
    - [步骤准备与停止条件](#preparing-steps-and-stop-conditions)
    - [裁剪消息](#pruning-messages)
    - [步骤中间件](#step-middleware)
- [工具调用审批](#tool-approvals)
    - [要求审批](#requiring-approval)
    - [查看审批并恢复执行](#inspecting-and-resuming-approvals)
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
        - [预设多步工具调用](#scripting-multi-step-tool-runs)
        - [模拟指定智能体和服务商](#faking-specific-agents-and-providers)
    - [测试图像生成](#testing-images)
    - [测试音频生成](#testing-audio)
    - [测试语音转写](#testing-transcriptions)
    - [测试向量嵌入](#testing-embeddings)
    - [测试分类](#testing-classification)

<a name="introduction"></a>
## 简介

`go.laravel.com/ai` 包通过统一的 API 接入 OpenAI、Anthropic、Google Gemini、ElevenLabs、xAI、TypeSafe、Ollama 和 Laravel Cloud 等 AI 服务商。借助 AI SDK，你可以构建支持工具调用和结构化输出的多步智能体，向浏览器流式发送响应，生成和编辑图像，合成语音、转写音频，生成嵌入向量并对内容进行分类。

如果只需发送一次请求，可将提示词传给 `ai.Prompt`，再传入 `context.Context` 执行请求，例如 `*web.Request`、队列任务上下文或命令上下文：

```go
res, err := ai.Prompt("Summarize this changelog in two bullets.").
	Run(ctx)

if err != nil {
	return err
}

// res.Text                -> the model's reply
// res.Usage.TotalTokens() -> total tokens used
```

当单条提示词无法满足需求时，可用 `ai.Agent` 定义可复用的智能体，为它配备工具，用 `.Output[T]()` 指定结构化输出，将 Token 流式发送到浏览器，或将多轮对话保存到数据库。可复用的智能体和工具通常放在 `agents/` 包中，与 `handlers/` 和 `models/` 包同级。

<a name="configuration"></a>
## 配置

Laravel 在应用启动时从环境变量配置内置的 AI 服务商。设置`AI_PROVIDER`选择默认文本服务商（`laravel-cloud`、`anthropic`、`openai`、`gemini`、`xai`、`ollama`或你在配置中注册的自定义名称）。你还可以为嵌入（`AI_EMBEDDINGS_PROVIDER`）、分类（`AI_CLASSIFICATION_PROVIDER`）、图像生成（`AI_IMAGES_PROVIDER`）、音频生成（`AI_AUDIO_PROVIDER`）和转写（`AI_TRANSCRIPTION_PROVIDER`）选择单独的默认服务商：

```env
AI_PROVIDER=laravel-cloud
AI_EMBEDDINGS_PROVIDER=laravel-cloud
AI_CLASSIFICATION_PROVIDER=laravel-cloud
AI_IMAGES_PROVIDER=gemini
AI_AUDIO_PROVIDER=openai
AI_TRANSCRIPTION_PROVIDER=openai
```

如果没有设置 `AI_PROVIDER`，Laravel 默认用 `laravel-cloud` 处理文本、向量嵌入和分类，用 `gemini` 生成图像（`AI_IMAGES_PROVIDER`），用 `openai` 生成音频和转写语音。在 Go 代码中，可通过 `config.Config` 中的 `config.AI` 查看各服务商的配置。

<a name="laravel-cloud"></a>
### Laravel Cloud

[Laravel Cloud 模型网关](https://laravel.com/cloud/docs/model-gateway)允许你的应用通过[Laravel Cloud](https://laravel.com/cloud)上的单个托管网关跨服务商调用模型：

- **多个服务商共用一个 API 密钥。**访问 Anthropic、OpenAI、Google、Amazon 和 Cloudflare 的模型，无需管理单独的账户、密钥或计费周期。
- **统一余额与支出限额。**从单一信用余额中提取并设置每个密钥的每月支出限额，以防止 AI 或智能体成本失控。
- **自动配置环境。**将模型网关资源附加到 Laravel Cloud 上的环境会自动注入`LARAVEL_CLOUD_MODEL_GATEWAY_API_KEY`，并在云控制台中进行使用情况跟踪。

由于`laravel-cloud`是文本、嵌入和分类的默认服务商，因此本地开发只需要网关密钥。从 Cloud 控制台或使用 Cloud CLI 创建一个并将其添加到`.env`：

```env
LARAVEL_CLOUD_MODEL_GATEWAY_API_KEY=your-gateway-key
```

模型 ID 使用`provider/model`格式，例如`anthropic/claude-sonnet-5-5`或`openai/gpt-6.2-sol`。Laravel 通过网关的 Anthropic 消息端点路由 Claude 模型，并通过无状态 Open Responses 自动路由其他文本模型。

请求默认转到`https://gateway.laravel.cloud`（`LARAVEL_CLOUD_MODEL_GATEWAY_URL`）。你可以用`LARAVEL_CLOUD_MODEL`、`LARAVEL_CLOUD_CHEAPEST_MODEL`、`LARAVEL_CLOUD_SMARTEST_MODEL`、`LARAVEL_CLOUD_EMBEDDING_MODEL`（默认为`amazon/nova-2-multimodal-embeddings`）、`LARAVEL_CLOUD_EMBEDDING_DIMENSIONS`和`LARAVEL_CLOUD_CLASSIFICATION_MODEL`（默认为`cloudflare/clef-2`）覆盖默认和层级模型。

> [!NOTE]
> Laravel Cloud 模型网关不获取远程文件 URL。附加内联字节、本地文件、存储路径或上传，而不是`ai.FromURL`。

<a name="anthropic"></a>
### Anthropic

要使用 Anthropic 的消息 API，请在`.env`文件中设置`ANTHROPIC_API_KEY`并将`AI_PROVIDER`切换为`anthropic`：

```env
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-5-5
```

可选覆盖包括`ANTHROPIC_URL`（默认为`https://api.anthropic.com`）、`ANTHROPIC_VERSION`（默认为`2023-06-01`）、`ANTHROPIC_CHEAPEST_MODEL`和`ANTHROPIC_SMARTEST_MODEL`。

<a name="openai"></a>
### OpenAI

设置`OPENAI_API_KEY`调用 OpenAI 的 Responses、Embeddings、Images、Audio、Transcriptions API：

```env
AI_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-6.2-sol
```

可选覆盖包括`OPENAI_URL`（默认为`https://api.openai.com/v1`）、`OPENAI_ORGANIZATION`、`OPENAI_PROJECT`、`OPENAI_CHEAPEST_MODEL`、`OPENAI_SMARTEST_MODEL`、`OPENAI_EMBEDDING_MODEL`（默认为`text-embedding-3-small`）、`OPENAI_EMBEDDING_DIMENSIONS`、`OPENAI_IMAGE_MODEL`、`OPENAI_AUDIO_MODEL`和`OPENAI_TRANSCRIPTION_MODEL`。

<a name="gemini"></a>
### Gemini

设置`GEMINI_API_KEY`调用 Google 的 Gemini 的文本、嵌入、分类、图像、语音和转写 API：

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-4-hydrogen
```

可选覆盖包括`GEMINI_URL`（默认为`https://generativelanguage.googleapis.com`）、`GEMINI_CHEAPEST_MODEL`、`GEMINI_SMARTEST_MODEL`、`GEMINI_EMBEDDING_MODEL`（默认为`gemini-embedding-2`）、`GEMINI_EMBEDDING_DIMENSIONS`、`GEMINI_CLASSIFICATION_MODEL`（默认为`gemini-decision-2`）、`GEMINI_IMAGE_MODEL`、`GEMINI_AUDIO_MODEL`和`GEMINI_TRANSCRIPTION_MODEL`。

<a name="elevenlabs"></a>
### ElevenLabs

要使用 ElevenLabs 生成语音或转写音频，请设置`ELEVENLABS_API_KEY`并在`eleven`处点`AI_AUDIO_PROVIDER`或`AI_TRANSCRIPTION_PROVIDER`：

```env
AI_AUDIO_PROVIDER=eleven
AI_TRANSCRIPTION_PROVIDER=eleven
ELEVENLABS_API_KEY=your-api-key
```

你可以使用`ELEVENLABS_AUDIO_MODEL`（默认为`eleven_multilingual_v2`）和`ELEVENLABS_TRANSCRIPTION_MODEL`（默认为`scribe_v2`）覆盖默认模型，或设置`ELEVENLABS_URL`以定位自定义基本 URL。ElevenLabs 仅支持音频生成和转写。

<a name="xai"></a>
### xAI

要使用 xAI 的 Grok 模型生成文本或图像，请设置`XAI_API_KEY`并在`xai`处点`AI_PROVIDER`或`AI_IMAGES_PROVIDER`：

```env
AI_PROVIDER=xai
AI_IMAGES_PROVIDER=xai
XAI_API_KEY=xai-...
```

可选覆盖包括`XAI_URL`（默认为`https://api.x.ai/v1`）、`XAI_MODEL`、`XAI_CHEAPEST_MODEL`、`XAI_SMARTEST_MODEL`和`XAI_IMAGE_MODEL`（默认为`grok-imagine-image-2.0`）。

<a name="typesafe"></a>
### TypeSafe

直接调用 TypeSafe 的 Jev 分类模型，设置`TYPESAFE_API_KEY`并将`AI_CLASSIFICATION_PROVIDER`切换为`typesafe`：

```env
AI_CLASSIFICATION_PROVIDER=typesafe
TYPESAFE_API_KEY=your-api-key
TYPESAFE_CLASSIFICATION_MODEL=jev-1.14.0
```

你可以设置`TYPESAFE_URL`来定位自定义基本 URL。TypeSafe 是一个分类服务商，不支持文本生成或嵌入。

<a name="ollama"></a>
### Ollama

将`AI_PROVIDER=ollama`指向本地 Ollama 服务器，无需 API 密钥即可在你自己的计算机上运行模型：

```env
AI_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.2
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
```

你还可以配置`OLLAMA_API_KEY`、`OLLAMA_CHEAPEST_MODEL`、`OLLAMA_SMARTEST_MODEL`。

<a name="default-models"></a>
### 默认模型

不要在代码库中对模型标识符进行硬编码，而是将三个可移植模型层之一传递给`.Model(...)`：`ai.Cheapest`、`ai.Balanced`或`ai.Smartest`。当你省略`.Model(...)`时，Laravel 将使用服务商的平衡默认值。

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

支持[嵌入](#embeddings)的服务商定义了默认的嵌入模型：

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

当你需要具体的模型标识符而不是层时，传递`ai.ModelID`：

```go
res, err := ai.Prompt("Draft a changelog entry.").
	Provider(ai.Provider("laravel-cloud")).
	Model(ai.ModelID("openai/gpt-6.2-sol")).
	Run(r)
```

<a name="providers-and-failover"></a>
### 服务商与故障转移

传入 `ai.Provider(name)`，可以为单个提示词或智能体指定服务商。如果对可用性要求较高，可以调用 `.Failover(...)`，按优先顺序列出服务商：

```go
res, err := ai.Prompt("Summarize the incident timeline.").
	Failover(
		ai.Provider("anthropic").WithModel(ai.Balanced),
		ai.Provider("openai").WithModel(ai.Balanced),
		ai.Provider("gemini").WithModel(ai.Balanced),
	).
	Run(r)
```

当尝试因速率限制（`*ai.RateLimitedError`）、过载（`*ai.OverloadedError`）、耗尽积分（`*ai.InsufficientCreditsError`）、超时或`5xx`服务器错误而失败时，Laravel 按顺序尝试每个服务商。客户端错误（`4xx`验证或错误凭据）会立即失败，而无需尝试后备服务商。

> [!NOTE]
> 在一轮多步调用中，只要本地工具已经执行，或已有数据块流式发送给客户端，Laravel 就不再切换服务商，以免重复产生副作用或导致输出不一致。

<a name="runtime-providers-and-user-keys"></a>
### 运行时指定服务商和用户密钥

如果你的应用允许租户自带 API 密钥 (BYOK) 或将请求路由到每个用户端点，请在运行时构建服务商目标，而不是从环境变量中读取：

```go
res, err := ai.Prompt("Analyze these quarterly numbers.").
	Provider(ai.OpenAI(tenant.OpenAIKey).WithModel(ai.Smartest)).
	Run(r)
```

Laravel 为每个内置服务商提供运行时构造函数：

```go
ai.Anthropic(apiKey)
ai.OpenAI(apiKey)
ai.Gemini(apiKey)
ai.LaravelCloud(apiKey)
ai.XAI(apiKey)
ai.ElevenLabs(apiKey)
ai.TypeSafe(apiKey)
ai.Ollama("http://gpu.internal:11434/v1")
ai.OpenAICompatible("https://api.groq.com/openai/v1", groqKey)
```

每个运行时目标支持`.WithModel(model)`、`.BaseURL(url)`、`.Header(key, value)`、`.Option(key, value)`，并且可以在`ai.Failover(...)`内混合运行时目标。

<a name="custom-providers"></a>
### 自定义服务商

要集成非内置的专有网关或模型服务商，请实现`ai.TextProvider`并将其注册到`laravel.Options.AIProviders`中（或通过`Registrar.AIProvider`从包中注册）：

```go
// bootstrap/app.go
laravel.Options{
	AIProviders: map[string]ai.TextProvider{
		"bedrock": bedrock.New(cfg),
	},
}
```

注册后，用`AI_PROVIDER=bedrock`或`ai.Provider("bedrock")`选择。如果你的服务商需要按请求运行时配置，请在`Options.AIDrivers`（或`Registrar.AIDriver`）中注册一个工厂，然后用`ai.Driver("bedrock", map[string]any{"region": tenant.Region})`选择它。

对于一次性内联服务商，用`ai.Custom(provider)`扩展包任意`ai.TextProvider`，或者用`ai.CustomService(name, provider)`扩展包任意`ai.EmbeddingProvider`、`ai.ClassificationProvider`、`ai.ImageProvider`、`ai.AudioProvider`或`ai.TranscriptionProvider`。

<a name="prompts"></a>
## 提示词

对于不需要可重用智能体定义的独立任务，用`ai.Prompt`构建请求并用`.Run(ctx)`或`.Stream(ctx)`完成：

```go
res, err := ai.Prompt("Rewrite this paragraph in plain English: " + draft).
	Instructions("Preserve technical accuracy while cutting jargon.").
	Run(r)
```

`ai.Pending[T]`上的每个构建器方法都会返回一个新的不可变副本，因此你可以在调用之间共享配置的基本提示词，而无需更改它。

<a name="prompt-options"></a>
### 提示词选项

直接在提示词或智能体上调整采样、预算、推理工作、HTTP 消息头、超时和特定于服务商的参数：

```go
res, err := ai.Prompt("Design a partitioning strategy for this schema.").
	Instructions("Explain tradeoffs concisely.").
	Model(ai.Smartest).
	Reasoning(ai.ReasoningHigh).
	MaxOutputTokens(2048).
	StopSequences("---").
	Seed(42).
	Timeout(45 * time.Second).
	Header("X-Request-Source", "architecture-review").
	Run(r)
```

你还可以为支持抽样控制的服务商和模型设置`.Temperature(0.2)`和`.TopP(0.9)`。禁止自定义采样参数的模型（例如 Claude 5.x、GPT-6.x 和推理模式）会自动忽略这些字段，因此共享智能体和故障转移链保持可移植性。在 Gemini 上，思考标记与`MaxOutputTokens`相对应，因此给出推理提示词，为思考和最终答案提供足够的预算。

要在不使用数据库对话存储的情况下提供显式多轮消息历史记录，请使用`ai.SystemMessage`、`ai.UserMessage`和`ai.AssistantMessage`调用`.Messages(...)`：

```go
res, err := ai.Prompt("What else should I pack?").
	Messages(
		ai.UserMessage("I am flying to Tokyo in November."),
		ai.AssistantMessage("Pack layers and a compact umbrella."),
	).
	Run(r)
```

<a name="attachments"></a>
### 附件

要随提示词发送图像、PDF、音频剪辑或其他文档，请将附件传递至`.Attach(...)`。

当内存中已有文件内容时使用`ai.FromBytes`，或者通过 URL 引用远程图像或文档时使用`ai.FromURL`：

```go
res, err := ai.Prompt("Extract the invoice total from this PDF.").
	Attach(ai.FromBytes(pdfBytes, "application/pdf")).
	Run(ctx)

description, err := ai.Prompt("Describe what is shown in this screenshot.").
	Attach(ai.FromURL("https://example.com/screen.png", "image/png")).
	Run(ctx)
```

要从默认[存储磁盘](filesystem.md)、指定存储磁盘或相对于应用基本路径的本地路径附加文件，请使用`ai.FromStorage`、`ai.FromDisk`或`ai.FromPath`。每个都从路径推断 MIME 类型和文件名，并在提示词运行时延迟读取文件：

```go
res, err := ai.Prompt("Summarize the line items on this invoice.").
	Attach(ai.FromStorage("invoices/2026-04.pdf")).
	Run(ctx)

report := ai.FromDisk("s3", "reports/q1.pdf")
terms := ai.FromPath("resources/terms.pdf")
```

要从多部分表单请求中附加`*web.Upload`，请将其用`ai.FromUpload`括起来：

```go
res, err := ai.Prompt("List every line item and the total.").
	Attach(ai.FromUpload(in.Receipt)).
	Run(r)
```

当你需要自定义显示文件名或覆盖任何附件上推断的 MIME 类型时，链`.Name(...)`和`.ContentType(...)`：

```go
invoice := ai.FromStorage("exports/42.bin").
	Name("invoice-42.pdf").
	ContentType("application/pdf")
```

<a name="agents"></a>
## 智能体

虽然一次性提示词非常适合快速生成，但大多数 AI 功能都无法满足单个提示词调用的需求。当你想要打包可重用的指令、工具、模型配置、中间件或结构化输出以便可以在处理函数、任务、命令和工作流之间共享它们时，请使用`ai.Agent`定义可重用智能体值。将智能体视为专注的助手（例如支持教练、计费专家或文档助手），你只需配置一次即可在应用需要的任何地方调用它。

<a name="defining-agents"></a>
### 定义智能体

按照惯例，将你的智能体与`handlers/`和`models/`包一起放置在`agents/`包中，将工具放在使用它们的智能体旁边或共享的`tools/`包中。

创建一个名为`ai.Agent(name)`的智能体。由于`ai.Definition[T]`是不可变的，你可以将智能体定义为包级值或从接受域输入的普通 Go 函数返回它们：

```go
// agents/support.go
package agents

import "go.laravel.com/ai"

var SupportCoach = ai.Agent("support-coach").
	Instructions("Help support engineers draft accurate, empathetic customer replies.").
	Model(ai.Balanced).
	MaxSteps(6)

func SupportCoachFor(plan string) ai.Definition[string] {
	return SupportCoach.Instructions(
		"Help support engineers reply to a customer on the " + plan + " plan.",
	)
}
```

<a name="invoking-agents"></a>
### 调用智能体

在智能体定义上调用`.Prompt(text)`以创建每轮`ai.Pending[T]`，覆盖任何每个请求选项或包含[附件](#attachments)（如果需要），然后调用`.Run(ctx)`：

```go
res, err := agents.SupportCoach.
	Prompt("Draft a reply explaining our refund window.").
	Run(r)

res, err = agents.SupportCoach.
	Prompt("Review the line items on this invoice.").
	Attach(ai.FromStorage("invoices/2026-04.pdf")).
	Run(r)
```

<a name="inspecting-the-response"></a>
#### 检查响应

`Run(ctx)`返回输入的`*ai.Response[T]`。对于文本智能体，`res.Output`和`res.Text`都保存最终的文本响应；对于结构化智能体，`res.Output`保存经过验证的 Go 结构，而`res.Text`保存原始 JSON 文本。

```go
res.Output           // T (string or your structured output struct)
res.Text             // Final assistant text
res.Reasoning        // Model reasoning summary, if any
res.Citations        // Web citations returned by hosted search tools
res.ToolCalls        // All tool calls requested across the run
res.ToolResults      // All tool results returned across the run
res.Messages         // Full message transcript for the turn
res.FinishReason     // ai.FinishStop, ai.FinishToolCalls, ai.FinishLength, ...
res.StoppedBy        // ai.StoppedNatural, ai.StoppedCondition, ai.StoppedAwaitingApproval, ...
res.Provider         // Provider that served the final step
res.Model            // Concrete model ID that answered
res.ConversationID   // Persisted conversation ID when Remember / ForUser is used
```

<a name="token-usage-and-steps"></a>
#### Token 用量与执行步骤

每个响应都会汇总`res.Usage`中所有步骤的 Token 计数。`InputTokens`保存发送到模型的提示词 Token 总数（包括缓存读取和缓存写入），`OutputTokens`保存生成的输出 Token 总数（包括推理 Token），`TotalTokens()`返回它们的总和：

```go
slog.InfoContext(r, "Agent run completed",
	"provider", res.Provider,
	"model", res.Model,
	"input_tokens", res.Usage.InputTokens,
	"output_tokens", res.Usage.OutputTokens,
	"total_tokens", res.Usage.TotalTokens(),
	"steps", len(res.Steps),
	"stopped_by", res.StoppedBy,
)
```

当服务商报告[提示词缓存](#prompt-caching)或推理使用时，`CacheReadTokens`、`CacheWriteTokens`和`ReasoningTokens`保存这些计数。当需要获取既没有从缓存读取也没有写入缓存的输入 Token 数量时，调用`UncachedInputTokens()`：

```go
cached := res.Usage.CacheReadTokens
uncached := res.Usage.UncachedInputTokens()
```

一些服务商还报告影响请求成本的详细信息，但不是 Token 计数，例如 Anthropic 的`speed`和网络搜索计数。每个步骤的`RawUsage`将服务商自己的`usage`对象保存为原始 JSON，因此你可以解码服务商发送的任何字段：

```go
for _, step := range res.Steps {
	if step.RawUsage == nil {
		continue
	}

	var usage struct {
		Speed         string `json:"speed"`
		ServerToolUse struct {
			WebSearchRequests int `json:"web_search_requests"`
		} `json:"server_tool_use"`
	}
	if err := json.Unmarshal(step.RawUsage, &usage); err != nil {
		return web.Fail(err)
	}

	slog.InfoContext(r, "Step finished",
		"step", step.Number,
		"speed", usage.Speed,
		"searches", usage.ServerToolUse.WebSearchRequests,
	)
}
```

当服务商报告没有使用时，`RawUsage`是`nil`，并且其中的密钥因服务商而异。

`res.Steps`按顺序记录每个完成的模型轮对话，而`res.StoppedBy`告诉你循环结束的原因（例如`ai.StoppedNatural`、`ai.StoppedMaxSteps`或`ai.StoppedAwaitingApproval`）。

<a name="returning-responses-from-handlers"></a>
#### 从处理函数返回响应

你可以在处理函数需要的任何响应中格式化并返回`res.Output`或`res.Text`（例如`web.JSON`、`web.Text`或 Inertia 页）。当你想要现成的 JSON 响应时，调用`res.Response()`将任意`*ai.Response[T]`直接变成`*web.Response`。

如果本轮对话因工具调用等待人工审批而暂停，`res.Response()` 会自动返回 `awaiting_approval` 载荷，其中包含 `pending_approvals` 和 `approval_token`：

```go
type AskInput struct {
	Question string `json:"question"`
}

func (f *AskInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Question, rule.Required),
	)
}

func Ask(r *web.Request) *web.Response {
	in, err := r.Validate[AskInput]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := agents.SupportCoach.Prompt(in.Question).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return res.Response()
}
```

调用`Run(r)`等待完整生成完成，然后再发送单个 HTTP 响应。要在 Token 到达时将其流式传输到浏览器，请调用`.Stream(r)`，而不是如[HTTP 流](#http-streams)所示。

<a name="prompt-caching"></a>
### 提示词缓存

当智能体每次发送长指令或许多工具定义时，请在智能体定义上或在单次调用上启用提示词缓存，以将这些块标记为服务商端缓存：

```go
var DocsAgent = ai.Agent("docs").
	Model(ai.ModelID("anthropic/claude-sonnet-5-5")).
	Instructions(referenceMarkdown).
	Tools(SearchDocs).
	CacheInstructions(true).
	CacheToolDefinitions(true)
```

Anthropic（直接并通过 Laravel Cloud 克劳德模型）将这些标志转换为短暂的`cache_control`断点，并且当服务商返回它们时`res.Usage`报告`CacheWriteTokens`和`CacheReadTokens`。

<a name="streaming"></a>
## 流式传输

当用户看到模型生成的标记时，长答案会感觉更快。调用`.Stream(ctx)`而不是`.Run(ctx)`，得到一个懒惰的`*ai.Stream[T]`。在你开始读取事件或从处理函数返回流之前，不会启动网络请求。

<a name="http-streams"></a>
### HTTP 流

从处理函数返回`stream.Response()`以将服务器发送的事件流式传输到浏览器：

```go
type ChatInput struct {
	Message string `json:"message"`
}

func (f *ChatInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Message, rule.Required),
	)
}

func Chat(r *web.Request) *web.Response {
	in, err := r.Validate[ChatInput]()
	if err != nil {
		return web.Fail(err)
	}

	return agents.SupportCoach.Prompt(in.Message).
		Stream(r).
		Response()
}
```

默认情况下，Laravel 会发出带有 JSON 负载的命名 SSE 事件（`stream_start`、`text_delta`、`tool_call`、`tool_progress`、`tool_result`、`step_finish`、`stream_end`）：

```text
event: stream_start
data: {"type":"stream_start","invocation_id":"...","agent":"support-coach"}

event: text_delta
data: {"type":"text_delta","delta":"Hello"}

event: text_delta
data: {"type":"text_delta","delta":", world!"}

event: stream_end
data: {"type":"stream_end","provider":"anthropic","model":"claude-sonnet-5-5"}
```

要与现有前端聊天库集成而不编写自定义 SSE 解析器，请将有线格式切换为[Vercel AI SDK 流协议](https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol)和`.Vercel()`（兼容`useChat`和`useCompletion`）或[智能体用户交互 (AG-UI) 协议](https://docs.ag-ui.com)和`.AGUI()`（兼容 CopilotKit 等 AG-UI 客户端）：

```go
// Vercel AI SDK stream protocol (sets x-vercel-ai-ui-message-stream: v1)
func ChatVercel(r *web.Request) *web.Response {
	in, err := r.Validate[ChatInput]()
	if err != nil {
		return web.Fail(err)
	}

	return agents.SupportCoach.Prompt(in.Message).
		Stream(r).
		Vercel()
}

// Agent User Interaction (AG-UI) protocol
func ChatAGUI(r *web.Request) *web.Response {
	in, err := r.Validate[ChatInput]()
	if err != nil {
		return web.Fail(err)
	}

	return agents.SupportCoach.Prompt(in.Message).
		Stream(r).
		AGUI()
}
```

一些 AG-UI 客户端，例如[谭栈 AI](https://tanstack.com/ai)，选择自己的`threadId`和`runId`，将它们与每个请求一起发送，并期望在响应中再次看到它们。默认情况下，Laravel 将[对话的](#storing-conversations)ID 报告为`threadId`，并为每个提示词生成新的`runId`。如需报告客户 ID，请在调用`AGUI`之前将其传递给`ThreadID`和`RunID`：

```go
type AGUIInput struct {
	Message  string `json:"message"`
	ThreadID string `json:"threadId"`
	RunID    string `json:"runId"`
}

func (f *AGUIInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Message, rule.Required),
	)
}

func ChatAGUI(r *web.Request) *web.Response {
	in, err := r.Validate[AGUIInput]()
	if err != nil {
		return web.Fail(err)
	}

	return agents.SupportCoach.Prompt(in.Message).
		Stream(r).
		ThreadID(in.ThreadID).
		RunID(in.RunID).
		AGUI()
}
```

当浏览器中途断开连接时，Laravel 会立即取消上游服务商的请求，以便你停止为未使用的 Token 付费。附加`.OnFinish(...)`以运行副作用，例如流完成后计费，`.OnError(...)`以记录流失败时的错误，例如当服务商中途过载时，以及`.OnAbort(...)`以检测早期断开连接。`OnAbort`收到应用上下文的未取消副本，因此日志记录和数据库写入仍然成功：

```go
return agents.SupportCoach.Prompt(in.Message).
	Stream(r).
	OnFinish(func(ctx context.Context, res *ai.Response[string]) error {
		return recordUsage(ctx, res.Usage)
	}).
	OnError(func(ctx context.Context, err error) {
		recordFailure(ctx, err)
	}).
	OnAbort(func(ctx context.Context) {
		slog.InfoContext(ctx, "client disconnected mid-stream")
	}).
	Response()
```

<a name="consuming-streams-in-go"></a>
### 在 Go 中消费流

在命令、任务或服务内部，每个事件的范围都超过`stream.Events()`，仅对于文本增量，范围超过`stream.Text()`。跳出循环会取消服务商请求并停止任何进一步的工具执行：

```go
stream := agents.SupportCoach.Prompt("Explain Go context cancellation.").Stream(ctx)

for delta, err := range stream.Text() {
	if err != nil {
		return err
	}
	fmt.Print(delta)
}
```

要检查工具调用、进度更新和最终一起键入的`*ai.Response[T]`，请迭代`stream.Events()`：

```go
for ev, err := range stream.Events() {
	if err != nil {
		return err
	}
	switch ev.Kind {
	case ai.StreamEventTextDelta:
		fmt.Print(ev.Delta)
	case ai.StreamEventToolProgress:
		fmt.Printf("\n[progress %s] %s\n", ev.ToolName, ev.Data)
	case ai.StreamEventFinish:
		fmt.Printf("\nTokens used: %d\n", ev.Response.Usage.TotalTokens())
	}
}
```

流产生以下`ai.StreamEventKind`值：

- **生命周期**: `StreamEventStart`, `StreamEventStepStart`, `StreamEventStepFinish`, `StreamEventFinish`
- **文字**: `StreamEventTextStart`, `StreamEventTextDelta`, `StreamEventTextEnd`
- **推理**: `StreamEventReasoningStart`, `StreamEventReasoningDelta`, `StreamEventReasoningEnd`
- **工具**: `StreamEventToolInputDelta`, `StreamEventToolInputError`, `StreamEventToolCall`, `StreamEventToolProgress`, `StreamEventToolResult`, `StreamEventApprovalRequest`
- **服务商元数据**: `StreamEventCitation`

如果你只需要排空流后的最终响应，请拨打`res, err := stream.Finish()`。

<a name="broadcasting-streams"></a>
### 广播流式内容

当智能体在后台任务中运行并通过 WebSocket 将实时更新推送到连接的浏览器时，请调用`stream.Broadcast(ctx, channels...)`。Laravel 将每个事件广播为`ai.<event_name>`（如`ai.text_delta`、`ai.tool_call`、`ai.stream_end`），并返回最终的`*ai.Response[T]`：

```go
ch := broadcast.Private("chats." + chatID)

res, err := agents.SupportCoach.Prompt(message).
	Stream(ctx).
	Broadcast(ctx, ch)
```

要了解有关通道和 WebSocket 的更多信息，请查看[广播](broadcasting.md)指南。

<a name="storing-conversations"></a>
## 保存对话

默认情况下，智能体调用是无状态的，不会向数据库写入任何内容。要跨 HTTP 请求持久保存多轮聊天记录，请注册 Laravel 的`ai.CreateTables`迁移以创建`agent_conversations`和`agent_conversation_messages`表：

```go
// database/migrations/migrations.go
var All = []db.Migration{
	{Name: "2026_01_01_000000_create_ai_tables", Run: ai.CreateTables},
}
```

接下来，将第一轮对话的范围限定为`.ForUser(...)`的所有者，并在每个后续轮对话中将返回的`ConversationID`传递给`.Continue(conversationID, owner)`：

```go
// Start a new conversation owned by the signed-in user...
first, err := agents.SupportCoach.Prompt("My invoice #1042 looks wrong.").
	ForUser(ai.OwnerFromContext(r)).
	ConversationTitle("Invoice #1042").
	Run(r)
if err != nil {
	return web.Fail(err)
}

// Continue the same conversation on a later request...
second, err := agents.SupportCoach.Prompt("Can you refund the duplicate charge?").
	Continue(first.ConversationID, ai.OwnerFromContext(r)).
	Run(r)
```

在单个聊天端点中，客户端可能会在第一条消息中省略`conversation_id`并在后续轮次中发送它，请使用`.Conversation(id, owner)`而不是在`ForUser`和`Continue`之间分支：

```go
res, err := agents.SupportCoach.Prompt(in.Message).
	Conversation(in.ConversationID, ai.OwnerFromContext(r)).
	Run(r)
```

当你传递`ai.Owner`（`ai.OwnerFromContext(r)`、`ai.OwnerFor(user.ID)`或`ai.OwnerForUser(user)`）时，Laravel 会在每次读取、继续和删除时强制执行所有权。如果另一个用户传递了其他人的`ConversationID`，Laravel 返回`*ai.ConversationNotFoundError`，`web.Fail`呈现为`404 Not Found`响应，而不会泄漏对话是否存在。

Laravel 在其步骤完成后立即保存每条消息，而不是等到整个轮对话完成。如果多步运行中途失败或客户端断开连接，则用户的提示词和任何已完成的工具调用都会保留在数据库中。

<a name="managing-conversations"></a>
### 管理对话

使用`ai.Conversations()`可以列出、检查或删除你的处理函数或任务中存储的对话。例如，要呈现用户的对话侧边栏或加载打开的聊天的历史记录：

```go
owner := ai.OwnerFromContext(r)

// List the user's 20 most recently updated conversations...
convs, err := ai.Conversations().ListFor(r, owner, 20)

// Load one conversation and its messages...
conv, err := ai.Conversations().Find(r, convID, owner)
msgs, err := ai.Conversations().Messages(r, convID, owner)

// Or load only the 50 most recent messages...
recent, err := ai.Conversations().RecentMessages(r, convID, 50, owner)

// Delete a conversation and all of its messages...
err = ai.Conversations().Delete(r, convID, owner)
```

`Find`、`Messages`、`RecentMessages`、`Delete`的`owner`参数是可选的。传递`ai.Owner`强制所有权，如果另一个用户拥有该对话，则返回`*ai.ConversationNotFoundError`（`404 Not Found`）；省略它可以让管理工具或后台任务仅通过 ID 查找或删除对话。

<a name="attachments-in-stored-conversations"></a>
### 已保存对话中的附件

当消息具有来自存储磁盘或本地路径的[附件](#attachments)时，Laravel 存储对每个文件的引用，并在以后的轮次中再次读取它，因此只要对话可以继续，就保留这些文件。如果文件已被删除，Laravel 会告诉模型附件不再可用并继续对话。上传的文件会与消息一起保存在数据库中，因此对于大型上传，请先[存储文件](filesystem.md)并附加`ai.FromStorage`。

<a name="limiting-loaded-messages"></a>
### 限制加载的消息数量

恢复对话时，Laravel 默认加载最近的 100 条消息（`ai.DefaultMaxConversationMessages`），并且如果中断分割了工具调用对，则裁剪任何领先的孤立工具结果消息。要更改该窗口，请在智能体定义或单个轮对话上调用`.MaxConversationMessages(...)`：

```go
var SupportCoach = ai.Agent("support-coach").
	MaxConversationMessages(50)

// Or override it for a single turn...
res, err := SupportCoach.Prompt("What did we decide?").
	Continue(conversationID, ai.OwnerFromContext(r)).
	MaxConversationMessages(25).
	Run(r)
```

<a name="pruning-old-conversations"></a>
### 清理旧对话

从计划任务中调用`ai.PruneConversations(ctx, olderThan)`以删除不活动的对话及其消息：

```go
// Delete conversations untouched for more than 30 days...
deleted, err := ai.PruneConversations(ctx, 30*24*time.Hour)
```

<a name="attaching-metadata"></a>
### 附加元数据

调用`.Meta(key, value)`将自定义 JSON 元数据（例如租户 ID 或请求源）与该轮对话的持久消息行一起存储：

```go
res, err := agents.SupportCoach.Prompt(question).
	ForUser(ai.OwnerFromContext(r)).
	Meta("tenant_id", tenant.ID).
	Run(r)
```

<a name="database-tables"></a>
### 数据库表

`ai.CreateTables`迁移创建两个表，你也可以直接查询它们（例如，呈现用户的对话侧边栏、检查 Token 用量或查找等待批准的轮对话）。

**`agent_conversations`**（索引为`(user_id, updated_at)`和`(updated_at)`）：

| 专栏 | 说明 |
| --- | --- |
| `id` | UUIDv7 字符串主键 |
| `user_id` | 可为空的所有者 ID 字符串 |
| `agent` | 拥有对话的智能体的名称 |
| `title` | 标题源自打开提示词或`.ConversationTitle(...)` |
| `pending_state` | 对话暂停等待工具审批的可为空 JSON 状态 |
| `created_at`, `updated_at` | 时间戳 |

**`agent_conversation_messages`**（索引为`(conversation_id, created_at)`和`(user_id)`）：

| 专栏 | 说明 |
| --- | --- |
| `id` | UUIDv7 字符串主键 |
| `conversation_id` | 链接至`agent_conversations.id` |
| `user_id` | 可为空的所有者 ID 字符串 |
| `agent` | 处理该轮对话的智能体人姓名 |
| `role` | `"system"`、`"user"`、`"assistant"`或`"tool"` |
| `status` | `"completed"`、`"awaiting_approval"`或`"failed"` |
| `content` | 用于显示或搜索的纯文本内容 |
| `parts` | 用于重放的序列化消息部分 JSON |
| `attachments` | 消息上发送的可为空的 JSON 附件 |
| `tool_calls` | 轮对话中请求的可空 JSON 工具调用 |
| `tool_results` | 本轮返回可空 JSON 工具结果 |
| `usage` | 助手回复中可空 JSON Token 的计数 |
| `meta` | 具有服务商元数据和自定义`.Meta(...)`字段的可为空 JSON |
| `created_at` | 时间戳 |

<a name="structured-output"></a>
## 结构化输出

应用需要有明确类型的数据时，可在智能体定义或提示词上调用 `.Output[T]()`。Laravel 会根据 `T` 的结构体标签生成 JSON Schema 并发给服务商。收到 JSON 响应后，Laravel 先按该 Schema 验证，再将结果解码到 `res.Output`：

```go
type TicketTriage struct {
	Category string   `json:"category" ai:"enum=billing|bug|feature|other"`
	Priority int      `json:"priority" description:"Urgency from 1 (low) to 5 (critical)" ai:"min=1,max=5"`
	Summary  string   `json:"summary" ai:"min_len=10,max_len=200"`
	Tags     []string `json:"tags" ai:"max_len=5"`
}

var Triager = ai.Agent("ticket-triager").
	Instructions("Classify incoming customer support tickets.").
	Output[TicketTriage]()

res, err := Triager.Prompt(ticket.Body).Run(r)
if err != nil {
	return web.Fail(err)
}

// res.Output has type TicketTriage...
priority := res.Output.Priority
```

调用`.Output[T]()`将保留已附加到智能体或提示词的所有工具、指令、中间件和服务商设置。你也可以直接用`ai.AgentOf[TicketTriage]("ticket-triager")`创建一个打字智能体。

<a name="ad-hoc-structured-output"></a>
### 临时指定输出结构

对于一次性提取，将`.Output[T]()`链接到`ai.Prompt`或直接从`ai.Structured[T]`开始：

```go
res, err := ai.Structured[TicketTriage]("Classify: " + ticket.Body).
	Model(ai.Cheapest).
	Run(r)
```

<a name="enums-and-field-descriptions"></a>
### 枚举与字段说明

使用标准`json`、`description`和`ai`结构标签指导模型并加强验证：

- `description:"..."`为字段添加 JSON Schema 描述。
- `ai:"enum=a|b|c"`将字符串字段限制为显式值列表。
- `ai:"min=N,max=N"`强制数字边界（或字符串和切片的最小/最大长度）。
- `ai:"min_len=N,max_len=N"`强制字符串上的符文计数或切片上的元素计数。
- `ai:"pattern=REGEX"`根据 Go 正则表达式验证字符串。
- `ai:"required"`或`ai:"optional"`覆盖字段是否为必填（指针字段和`omitempty`/`omitzero`字段默认为可选）。

对于无法用结构体标签表达的模式，请在你的类型上实现`ai.SchemaProvider`（`Schema() ai.Schema`）。

<a name="validating-model-output"></a>
### 验证模型输出

Laravel 在解码为 Go 之前根据你的模式约束验证模型的原始 JSON。如果第一个响应违反约束或包含无效的 JSON，Laravel 会自动运行一次修复重试，将验证错误反馈给模型。如果修复后的响应仍然无法验证，则`Run`返回`*ai.InvalidOutputError`。

<a name="tools"></a>
## 工具

工具允许智能体查找实时数据库行、调用内部服务或代表用户采取操作。当模型请求工具调用时，Laravel 验证参数，运行 Go 处理函数，将 JSON 结果反馈给模型，并继续循环，直到模型产生最终答案或达到停止条件。

<a name="defining-tools"></a>
### 定义工具

用`ai.Function[In, Out]`构建一个类型工具。Laravel 从`In`导出工具的输入 JSON 模式，验证传入的参数，并将`Out`编组回模型的 JSON：

```go
type OrderLookup struct {
	OrderID string `json:"order_id" description:"The order identifier, such as ord_1042"`
}

type OrderSummary struct {
	ID     string `json:"id"`
	Status string `json:"status"`
	Total  int64  `json:"total_cents"`
}

var LookupOrder = ai.Function("lookup_order", "Look up an order's current status and total.",
	func(ctx context.Context, in OrderLookup) (OrderSummary, error) {
		order, err := db.Table("orders").
			WhereEq("id", in.OrderID).
			First[OrderSummary](ctx)
		if err != nil {
			return OrderSummary{}, err
		}
		return order, nil
	},
)

var OrderAgent = ai.Agent("order-assistant").
	Instructions("Answer customer questions about their orders.").
	Tools(LookupOrder)
```

<a name="accessing-services-and-the-database"></a>
#### 访问服务和数据库

每个刀柄均从`Run(ctx)`或`Stream(ctx)`接收有效的`context.Context`。这意味着`services.From(ctx)`、`db`查询（包括任何打开的`db.Transaction`）、`cache`、`storage`和`auth.ID(ctx)`在工具处理函数中的工作方式与它们在 HTTP 处理函数中的工作方式相同。

当智能体在 HTTP 请求外部运行时，例如在排队任务或工作流步骤内，如果你的工具显示为`auth.ID(ctx)`，则在运行智能体之前将用户附加到带有`auth.WithUser`的上下文：

```go
ctx = auth.WithUser(ctx, &user)

res, err := OrderAgent.Prompt("Summarize my recent orders.").Run(ctx)
```

<a name="tool-context"></a>
#### 工具上下文

在工具处理函数中调用 `ai.ToolContextFrom(ctx)` 可读取当前的 `CallID`、`ToolName`、`InvocationID` 和 `StepNumber`，便于记录日志或关联调用。流式执行耗时较长的工具时，可调用 `ai.Progress(ctx, data)` 实时向客户端报告进度：

```go
var RunReport = ai.Function("run_report", "Generate a quarterly sales report.",
	func(ctx context.Context, in ReportInput) (ReportResult, error) {
		tc := ai.ToolContextFrom(ctx)
		slog.InfoContext(ctx, "Building sales report",
			"invocation_id", tc.InvocationID,
			"call_id", tc.CallID,
			"step", tc.StepNumber,
		)

		_ = ai.Progress(ctx, map[string]any{"stage": "querying", "percent": 25})
		rows, err := loadSalesRows(ctx, in.Quarter)
		if err != nil {
			return ReportResult{}, err
		}

		_ = ai.Progress(ctx, map[string]any{"stage": "summarizing", "percent": 80})
		return summarizeSales(rows), nil
	},
)
```

工具执行期间，进度更新只会实时推送给客户端，不会发送给 AI 服务商，因此各服务商的行为一致。Laravel 默认的 SSE 流会为每次更新发送一个 `tool_progress` 事件。`.Vercel()` 流会发送带有 `preliminary: true` 的 `tool-output-available` 数据块，`.AGUI()` 流则会发送 `CUSTOM` 事件（`name: "tool_progress"`）。在非流式场景下（例如队列任务或 `.Run(ctx)`），调用 `ai.Progress` 不会产生任何效果。

<a name="concurrency-and-errors"></a>
### 并发与错误处理

默认情况下，Laravel 按顺序执行工具调用（`ToolConcurrency(1)`），确保数据库事务与有顺序要求的副作用按预期执行。若智能体提供的只读工具彼此独立，可以通过`.ToolConcurrency(n)`在同一步中并行执行它们：

```go
var ResearchAgent = ai.Agent("researcher").
	Tools(SearchDocs, FetchMetrics).
	ToolConcurrency(4)
```

可为任意 `ai.Tool` 调用 `.Timeout(10 * time.Second)`，单独设置超时时间。如果工具处理函数返回错误或触发 panic，Laravel 会捕获异常、派发 `ai.ToolFailed` 事件，并向模型返回带有错误信息的 `ai.ToolResult`。这样模型就能尝试恢复或解释失败原因，避免请求中断。

<a name="sub-agents"></a>
### 子智能体

对于复杂的工作流，可以将任务拆分给各有专长的子智能体。借助`ai.AgentTool`，可以将任意`ai.Definition[T]`封装为工具，由主智能体调用并分派任务。

主模型决定委派任务时，会用提示词字符串调用子智能体工具。子智能体使用自己的模型、指令和工具执行任务，并将最终结果返回给主智能体。如果子智能体使用[结构化输出](#structured-output)，结果会自动序列化为 JSON：

```go
var BillingSpecialist = ai.Agent("billing-specialist").
	Instructions("Investigate billing discrepancies, refunds, and invoice history.").
	Tools(LookupInvoice, LookupRefunds)

var FrontDesk = ai.Agent("front-desk").
	Instructions("Help customers with general questions and delegate billing issues.").
	Tools(
		LookupOrder,
		ai.AgentTool(
			"ask_billing",
			"Investigate billing discrepancies, refunds, and invoice history.",
			BillingSpecialist,
		),
	)
```

<a name="dynamic-and-provider-tools"></a>
### 动态工具与服务商内置工具

<a name="dynamic-tools"></a>
#### 动态工具

当工具的架构仅在运行时已知时，例如从 MCP 服务器加载的工具或数据库定义的 Webhooks，请使用`ai.Dynamic`创建它并将其附加到任何智能体或提示词：

```go
mcpTool := ai.Dynamic("query_crm", "Search CRM contacts.", runtimeSchema,
	func(ctx context.Context, args jsontext.Value) (any, error) {
		return callRemoteMCP(ctx, "query_crm", args)
	},
)

res, err := ai.Prompt("Find open deals for Acme Corp.").
	Tools(mcpTool).
	Run(r)
```

<a name="provider-tools"></a>
#### 服务商内置工具

除了本地工具，还可以启用服务商托管的功能：

```go
res, err := ai.Prompt("What changed in Go 1.27?").
	Tools(
		ai.WebSearch(ai.AllowedDomains("go.dev"), ai.MaxUses(3)),
		ai.WebFetch(),
		ai.CodeExecution(),
		ai.FileSearch("vs_docs_123"),
	).
	Run(r)
```

Laravel Cloud 模型网关不运行服务商工具，因此`laravel-cloud`在发送请求之前拒绝它们。

<a name="tool-choice-and-repair"></a>
### 工具选择与调用修复

要强制模型调用工具，请将`ai.ToolChoiceRequired`或`ai.ToolChoiceNamed("...")`传递给`.ToolChoice(...)`（或`ai.ToolChoiceNone`以禁用提示词工具）：

```go
// Require the model to call at least one tool...
res, err := OrderAgent.Prompt("Check order #42").
	ToolChoice(ai.ToolChoiceRequired).
	Run(r)

// Or require a specific tool by name...
res, err = OrderAgent.Prompt("Check order #42").
	ToolChoice(ai.ToolChoiceNamed("lookup_order")).
	Run(r)
```

如果模型幻觉拼写错误的工具名称或格式错误的参数，请注册`.RepairToolCall(...)`以检查失败并返回正确的`*ai.ToolCall`。默认情况下，未修复的未知工具名称会导致运行失败，提示词`*ai.NoSuchToolError`；启用`.RepairUnknownTools(true)`将可用工具列表作为工具错误结果发送回模型，以便模型可以重试下一步（这也会将默认步骤预算增加 1）：

```go
agent := ai.Agent("assistant").
	Tools(LookupOrder).
	RepairUnknownTools(true).
	RepairToolCall(func(ctx context.Context, rc ai.ToolRepairContext) (*ai.ToolCall, error) {
		if rc.Call.Name == "get_order" {
			fixed := rc.Call
			fixed.Name = "lookup_order"
			return &fixed, nil
		}
		return nil, nil
	})
```

<a name="controlling-the-step-loop"></a>
## 控制多步执行

每个使用工具的智能体都会运行一个步骤循环：准备步骤、调用模型、验证输出或执行工具，然后重复直到模型完成或达到限制。Laravel 为你提供轻量级的每个智能体挂钩（`PrepareStep`、`OnStart`、`OnStepStart`、`OnStepFinish`、`OnToolStart`、`OnToolFinish`、`StopWhen`）和可组合`ai.Middleware`，因此你可以自定义循环而无需重写它。

<a name="preparing-steps-and-stop-conditions"></a>
### 步骤准备与停止条件

使用`.PrepareStep(...)`调整模型层、说明、工具、工具选择或每次模型调用之前的消息。例如，你可能会在步骤 1 上强制使用更便宜的模型的研究工具，然后切换到`ai.Smartest`进行最终综合：

```go
var Analyst = ai.Agent("analyst").
	Tools(LookupMetrics).
	MaxSteps(8).
	PrepareStep(func(ctx context.Context, step *ai.PendingStep) error {
		if step.StepNumber == 1 {
			step.Model = ai.Cheapest
			step.ToolChoice = ai.ToolChoiceRequired
		} else {
			step.Model = ai.Smartest
			step.ToolChoice = ai.ToolChoiceAuto
		}
		return nil
	}).
	StopWhen(ai.TokenBudgetExceeds(50_000))
```

内置停止条件有`ai.StepCountIs(n)`、`ai.HasToolCall(name)`、`ai.TokenBudgetExceeds(tokens)`、`ai.FinishReasonIs(reason)`、`ai.AnyStop(...)`、`ai.AllStop(...)`。

你还可以将`.PrepareStep(...)`和`.StopWhen(...)`附加到单个提示词调用中，然后检查`res.StoppedBy`以查看循环结束的原因：

```go
res, err := Analyst.Prompt("Summarize Q3 churn drivers.").
	PrepareStep(func(ctx context.Context, step *ai.PendingStep) error {
		step.MaxOutputTokens = 1024
		return nil
	}).
	StopWhen(ai.AnyStop(
		ai.StepCountIs(6),
		ai.HasToolCall("finish"),
		ai.TokenBudgetExceeds(25_000),
	)).
	Run(r)
if err != nil {
	return err
}

switch res.StoppedBy {
case ai.StoppedNatural:
	// The model finished normally...
case ai.StoppedMaxSteps, ai.StoppedCondition:
	// Hit a step limit or stop condition...
case ai.StoppedMiddleware:
	// Halted by step middleware...
case ai.StoppedAwaitingApproval:
	// Paused waiting for tool approval...
}
```

如果循环到达`.MaxSteps(n)`而没有自然结束或符合停止条件，则`Run`返回`*ai.TooManyStepsError`。

<a name="pruning-messages"></a>
### 裁剪消息

长的工具循环会积累大量的工具输出和推理块，从而增加 Token 成本或拥挤上下文窗口。在`PrepareStep`内调用`ai.PruneMessages`以保持发送到服务商的内存中消息紧凑，同时始终保留系统消息并避免孤立的工具结果轮换。这永远不会从持久化的[谈话](#storing-conversations)中删除消息：

```go
PrepareStep(func(ctx context.Context, step *ai.PendingStep) error {
	step.Messages = ai.PruneMessages(step.Messages, ai.PruneOptions{
		KeepLastMessages:      20,
		DropToolResultsBefore: 6,
		DropReasoning:         true,
	})
	return nil
})
```

<a name="step-middleware"></a>
### 步骤中间件

当你想要在多个智能体之间重复使用日志记录、护栏、速率限制或权限检查时，请将它们打包为带有`Step`和/或`Tool`拦截器的`ai.Middleware`，并附加它们与`.Use(...)`：

```go
var AuditMiddleware = ai.Middleware{
	Step: func(ctx context.Context, step *ai.PendingStep, next ai.NextStep) (ai.StepOutcome, error) {
		outcome, err := next(ctx, step)
		if err != nil {
			return outcome, err
		}
		if outcome.Step.Usage.TotalTokens() > 25_000 {
			outcome.Action = ai.StopStep()
		}
		return outcome, nil
	},
	Tool: func(ctx context.Context, call ai.ToolCall, next ai.NextTool) (ai.ToolResult, error) {
		return next(ctx, call)
	},
}

var SupportAgent = ai.Agent("support").Use(AuditMiddleware)
```

在`outcome.Action`上返回`ai.StopStep()`在当前步骤之后用`ai.StoppedMiddleware`干净地结束循环。使用`PrepareStep`和`StopWhen`指定针对某一智能体的规则；当你需要包装服务商或工具调用、缓存响应或跨多个智能体重用一项策略时，请使用`ai.Middleware`。

<a name="tool-approvals"></a>
## 工具调用审批

有些工具会带来现实世界的后果，例如发放退款、删除记录或部署版本。将这些工具标记为人工批准，以便 Laravel 在执行它们之前暂停智能体循环，并仅在人员批准或拒绝每次调用后才恢复。

<a name="requiring-approval"></a>
### 要求审批

调用`.NeedsApproval()`在工具执行之前始终需要人工确认：

```go
type DeleteFileInput struct {
	Path string `json:"path"`
}

var DeleteFile = ai.Function("delete_file", "Delete a file from storage.",
	func(ctx context.Context, in DeleteFileInput) (string, error) {
		if err := storage.Delete(ctx, in.Path); err != nil {
			return "", err
		}
		return "Deleted " + in.Path, nil
	},
).NeedsApproval()
```

当一揽子批准过于严格时，调用`.NeedsApprovalWhen(fn)`根据工具的参数动态决定：

```go
type RefundInput struct {
	OrderID string  `json:"order_id"`
	Amount  float64 `json:"amount"`
}

var IssueRefund = ai.Function("issue_refund", "Issue a refund for an order.",
	func(ctx context.Context, in RefundInput) (map[string]any, error) {
		order, err := model.Find[models.Order](ctx, in.OrderID)
		if err != nil {
			return nil, err
		}
		if err := auth.Authorize(ctx, policies.RefundOrder(&order)); err != nil {
			return nil, err
		}

		return processRefund(ctx, in.OrderID, in.Amount)
	},
).NeedsApprovalWhen(func(ctx context.Context, in RefundInput) (bool, error) {
	return in.Amount >= 100, nil
})
```

Laravel 在`RepairToolCall`运行后重新评估批准谓词，因此修复的参数永远无法绕过条件批准检查。

批准工具调用不会检查是否允许用户执行该操作，因此请在工具内授权该操作，就像在路由处理函数中一样。在本例中，`RefundOrder`策略决定用户是否可以退款。要了解有关编写策略的更多信息，请查看[授权指南](authorization.md#writing-policies)。

<a name="inspecting-and-resuming-approvals"></a>
### 查看审批并恢复执行

当一个或多个工具需要批准时，`Run`返回带有`res.AwaitingApproval() == true`、`res.StoppedBy == ai.StoppedAwaitingApproval`、`res.PendingApprovals`列表以及经过`APP_KEY`加密和验证的密封`res.ApprovalToken`的响应，因此客户端无法篡改待处理的工具参数或历史记录。如果该轮对话由数据库对话（`ForUser`、`Continue`、`Conversation`或`Remember`）支持，则 Laravel 将保存对话行上的待处理状态，并期望你通过`Resume(conversationID, decisions, owner)`恢复：

```go
res, err := BillingAgent.Prompt("Refund $120 on order #99.").
	ForUser(ai.OwnerFromContext(r)).
	Run(r)
if err != nil {
	return web.Fail(err)
}

if res.AwaitingApproval() {
	for _, approval := range res.PendingApprovals {
		// approval.CallID, approval.ToolName, approval.Arguments...
	}
}
```

用`ai.Approve(callID)`、`ai.ApproveWith(callID, editedArgs)`、`ai.Deny(callID, reason)`和`ai.AlwaysApprove(callID)`建立决策：

```go
decisions := ai.Approve(callID)
// Or edit arguments before execution:
decisions = ai.ApproveWith(callID, RefundInput{OrderID: "ord_1042", Amount: 50})
// Or deny with feedback the model sees:
decisions = ai.Deny(callID, "Order is past the 30-day refund window.")
// Or approve and skip future prompts for this tool in the resumed turn:
decisions = ai.AlwaysApprove(callID)
```

Laravel 在执行任何批准的工具之前，针对每个待处理的调用验证整个`Decisions`集。如果调用 ID 丢失、未知或 Token 被篡改，Laravel 将返回`*ai.ApprovalMismatchError`（HTTP `409 Conflict`），而无需执行任何工具。

在[流媒体](#streaming)期间，暂停会在 Laravel 的默认 SSE 流上发出`tool_approval_request`事件，在`.Vercel()`流上发出本机工具审批部分，并在`.AGUI()`流上发出中断。

<a name="complete-approval-flow"></a>
### 完整审批流程

对于数据库支持的对话，批准流程跨越两个 HTTP 处理函数。首先，用`.ForUser(...)`或`.Conversation(...)`开始对话。当工具需要批准时，`res.Response()`返回对话 ID 以及待处理的工具调用列表，以便你的前端可以提示用户：

```go
type StartRefundInput struct {
	Message string `json:"message"`
}

func (f *StartRefundInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Message, rule.Required),
	)
}

func StartRefundChat(r *web.Request) *web.Response {
	in, err := r.Validate[StartRefundInput]()
	if err != nil {
		return web.Fail(err)
	}

	res, err := BillingAgent.Prompt(in.Message).
		ForUser(ai.OwnerFromContext(r)).
		Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return res.Response()
}
```

接下来，添加第二路由来接受用户对暂停对话的决定。读取用户是否批准了每次调用，构建`ai.Decisions`，并将其传递给`agent.Resume(conversationID, decisions, owner)`以执行批准的工具并继续智能体循环：

```go
type DecideRefundInput struct {
	Decisions map[string]bool `json:"decisions"`
}

func (f *DecideRefundInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Decisions, rule.Required),
	)
}

func DecideRefund(r *web.Request) *web.Response {
	in, err := r.Validate[DecideRefundInput]()
	if err != nil {
		return web.Fail(err)
	}

	decisions := ai.NewDecisions()
	for callID, approved := range in.Decisions {
		if approved {
			decisions = decisions.Approve(callID)
		} else {
			decisions = decisions.Deny(callID, "The user declined.")
		}
	}

	convID := ai.ConversationID(r.PathValue("conversation"))

	res, err := BillingAgent.Resume(
		convID,
		decisions,
		ai.OwnerFromContext(r),
	).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return res.Response()
}
```

当`res.Response()`返回`awaiting_approval`时，你的前端呈现待处理的调用，并将用户的选择发布回决策端点，每个工具调用 ID 使用`true`或`false`：

```json
{
	"decisions": {
		"call_abc": true,
		"call_def": false
	}
}
```

对于没有会话表的无状态流，将`approval_token`绑定到`ai.ApprovalToken`字段（或调用`ai.ParseApprovalToken(raw)`）并使用`agent.ContinueWith(token, decisions).Run(r)`恢复：

```go
res, err := BillingAgent.ContinueWith(in.ApprovalToken, decisions).Run(r)
```

<a name="combining-approvals-with-workflows"></a>
### 将审批与工作流结合

批准暂停在持久[工作流](workflows.md)内自然起作用。在工作流步骤内运行初始智能体调用，在等待经理数小时或数天的决定时使用`run.WaitFor(...)`暂停工作流，并在下一步中从`ApprovalToken`恢复智能体。因为`ai.Decisions`干净地序列化为 JSON，所以你可以直接通过`workflow.Token[ai.Decisions]`传递它：

```go
type ProposeResult struct {
	Text  string           `json:"text"`
	Token ai.ApprovalToken `json:"token"`
}

func RefundSignal(orderID string) workflow.Token[ai.Decisions] {
	return workflow.Token[ai.Decisions]("refund-approval:" + orderID)
}

type RefundWorkflow struct {
	OrderID string `json:"order_id"`
}

func (w RefundWorkflow) Handle(run *workflow.Run) (string, error) {
	proposed, err := run.Step("propose", func(ctx context.Context) (ProposeResult, error) {
		res, err := BillingAgent.Prompt("Review and refund order " + w.OrderID).Run(ctx)
		if err != nil {
			return ProposeResult{}, err
		}
		if res.AwaitingApproval() {
			if err := notifyManager(ctx, w.OrderID, res.PendingApprovals); err != nil {
				return ProposeResult{}, err
			}
		}
		return ProposeResult{Text: res.Text, Token: res.ApprovalToken}, nil
	})
	if err != nil || proposed.Token.IsZero() {
		return proposed.Text, err
	}

	decisions, err := run.WaitFor(RefundSignal(w.OrderID))
	if err != nil {
		return "", err
	}

	return run.Step("complete", func(ctx context.Context) (string, error) {
		res, err := BillingAgent.ContinueWith(proposed.Token, decisions).Run(ctx)
		if err != nil {
			return "", err
		}
		return res.Text, nil
	})
}
```

当经理批准或拒绝你的申请中的退款时，请使用`workflow.Resume`将他们的决定传递给等待工作流：

```go
func ApproveRefund(r *web.Request) *web.Response {
	user := auth.User[models.User](r)
	if user == nil || !user.IsManager {
		return web.Abort(http.StatusForbidden)
	}

	signal := RefundSignal(r.PathValue("order"))
	_, err := workflow.Resume(r, signal, ai.Approve(r.FormValue("call_id")))
	if err != nil {
		return web.Fail(err)
	}

	return web.RedirectBack(r)
}
```

由于等待 Token 是标识符而不是密钥，因此请使用[授权](authorization.md)或[签名网址](urls.md#signed-urls)保护批准路径。一旦`workflow.Resume`做出决定，Laravel 唤醒工作流，重放存储的`"propose"`结果，而无需再次调用模型，并运行`"complete"`以完成智能体轮次。因为`issue_refund`对登录用户进行授权，所以将用户的 ID 存储在工作流结构体中，并用`auth.WithUser`将其附加到每个步骤中。

<a name="images"></a>
## 图像

`ai.Image`助手通过`gemini`、`openai`、`xai`或任何`OpenAICompatible`服务商生成和编辑图像。在返回的`*ai.ImageResponse`上调用`Bytes()`会为你提供原始编码图像字节（`[]byte`，例如 PNG 或 JPEG）及其`MimeType()`，准备好从带有`Response()`的 HTTP 处理函数返回，用`DataURL()`或[存储在磁盘上](#storing-images)进行编码：

```go
// handlers/images.go
package handlers

import (
	"go.laravel.com/ai"
	"go.laravel.com/web"
)

func Cover(r *web.Request) *web.Response {
	img, err := ai.Image("A watercolor coffee shop at sunrise").Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return img.Response()
}
```

检查`img.Usage`以及`img.Provider`和`img.Model`报告的 Token 计数（`TotalTokens()`、`ImageInputTokens`和`ImageOutputTokens`）。

<a name="generating-and-editing-images"></a>
### 生成和编辑图像

用`.Square()`、`.Portrait()`、`.Landscape()`或`.Size(ai.ImageSize("16:9"))`控制图像的宽高比，并用`ai.ImageQualityLow`、`ai.ImageQualityMedium`或`ai.ImageQualityHigh`选择输出质量。由于图像生成可能比文本调用需要更长的时间，因此`.Timeout(...)`默认为 120 秒：

```go
img, err := ai.Image("A donut sitting on a sunlit kitchen counter").
	Landscape().
	Quality(ai.ImageQualityHigh).
	Timeout(90 * time.Second).
	Run(r)
```

要将生成的图像直接嵌入`<img>`标签或 JSON 响应中而不先将其写入磁盘，请调用`DataURL()`将其编码为 base64 `data:` URI：

```go
img, err := ai.Image("A minimal logo for a weather app").Run(r)
if err != nil {
	return web.Fail(err)
}

dataURL := img.DataURL()
// "data:image/png;base64,..."
```

<a name="editing-images"></a>
#### 编辑图像

要编辑现有图像或指导新图像的风格，请附加参考图像`.Attach(...)`或`.Upload(file)`。你可以传递存储中的任何`ai.Attachment`、本地路径、URL、原始字节或请求中上传的`*web.Upload`文件：

```go
styled, err := ai.Image("Make this photo look like an oil painting.").
	Upload(in.Photo).
	Landscape().
	Run(r)
```

当使用 OpenAI 进行编辑时，你还可以通过`.Mask(...)`传递一个透明蒙版来限制对特定区域的更改：

```go
edited, err := ai.Image("Replace the background with a mountain lake.").
	Attach(ai.FromStorage("products/mug.png")).
	Mask(ai.FromStorage("products/mug-mask.png")).
	Provider(ai.Provider("openai")).
	Run(r)
```

<a name="returning-multiple-images"></a>
#### 返回多张图像

当你传递`n`到`.ProviderOption(...)`时，OpenAI 和 xAI 可以在一次请求中返回多张图片。通过`res.Images`、`res.Len()`、`res.First()`检查每一张生成的图像：

```go
res, err := ai.Image("A minimal logo for a weather app").
	Provider(ai.Provider("openai")).
	ProviderOption("openai", "n", 4).
	Run(r)
if err != nil {
	return web.Fail(err)
}

for _, generated := range res.Images {
	if _, err := generated.Store(r, "logos"); err != nil {
		return web.Fail(err)
	}
}
```

<a name="image-providers-and-failover"></a>
#### 服务商与故障转移

使用`.Provider(...)`和`.Model(...)`覆盖任何调用中的服务商或模型，调用`.Failover(...)`在服务商不可用时自动回退，或者提供运行时服务商目标，例如`ai.OpenAI(key)`或`ai.XAI(key)`：

```go
img, err := ai.Image("A minimalist mountain cabin at dusk").
	Failover(ai.Provider("gemini"), ai.Provider("openai")).
	Run(r)

custom, err := ai.Image("A minimalist mountain cabin at dusk").
	Provider(ai.OpenAI(user.OpenAIKey)).
	Model("gpt-image-2.6-flare").
	Run(r)
```

<a name="storing-images"></a>
### 保存图像

每个`*ai.ImageResponse`和`ai.GeneratedImage`提供`.Store(ctx, directory, opts...)`和`.StoreAs(ctx, directory, name, opts...)`将生成的图像写入你配置的[存储磁盘](filesystem.md)。两种方法都写入到你的默认磁盘，或者当你通过`ai.Disk(name)`时写入指定磁盘。如果`name`省略文件扩展名，Laravel 会附加与图像的 MIME 类型匹配的扩展名（也可从`.Extension()`获得）：

```go
img, err := ai.Image("A vintage travel poster of Lisbon").
	Portrait().
	Run(r)
if err != nil {
	return web.Fail(err)
}

path, err := img.Store(r, "posters")
if err != nil {
	return web.Fail(err)
}

publicPath, err := img.StoreAs(
	r,
	"posters",
	"lisbon.png",
	ai.Disk("public"),
)
```

由于图像生成可能需要几秒钟的时间，因此请考虑从[排队任务](queues.md)分派它，而不是阻止 HTTP 请求。

<a name="audio"></a>
## 音频

`ai.Audio`助手使用`openai`、`gemini`、`eleven`或任何`OpenAICompatible`服务商将文本转换为语音。返回的`*ai.AudioResponse`与`res.MimeType`一起保存原始编码的音频文件字节（`res.Bytes`，例如 MP3 或 WAV），准备从带有`Response()`的 HTTP 处理函数返回，用`DataURL()`或[存储在磁盘上](#storing-audio)嵌入到`<audio>`标签中：

```go
// handlers/audio.go
package handlers

import (
	"go.laravel.com/ai"
	"go.laravel.com/web"
)

func DigestAudio(r *web.Request) *web.Response {
	audio, err := ai.Audio("Welcome to your weekly digest.").Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return audio.Response()
}
```

检查`audio.Usage`与`audio.Provider`和`audio.Model`一起报告的 Token 计数。

<a name="generating-speech"></a>
### 语音合成

用`.Female()`或`.Male()`选择默认语音，或用`.Voice(...)`传递服务商特定的语音名称或 ElevenLabs 语音 ID。你还可以用`.Instructions(...)`来指导节奏、语气或重音：

```go
audio, err := ai.Audio("All hands on deck, the release is live!").
	Female().
	Instructions("Speak with warm enthusiasm.").
	Run(r)

custom, err := ai.Audio("Your shipment arrives tomorrow morning.").
	Voice("nova").
	Provider(ai.Provider("openai")).
	Run(r)
```

用`.Provider(...)`切换服务商，调用`.Failover(...)`进行自动故障转移，或传递服务商特定的选项，例如 ElevenLabs'`output_format`和`voice_settings`到`.ProviderOption(...)`：

```go
audio, err := ai.Audio("Breaking news from the studio.").
	Female().
	Provider(ai.Provider("eleven")).
	ProviderOption("eleven", "output_format", "mp3_44100_128").
	ProviderOption("eleven", "voice_settings", map[string]any{"stability": 0.6}).
	Run(r)
```

OpenAI 和 ElevenLabs 默认返回 MP3 音频（`audio/mpeg`）。Gemini 返回原始 PCM 音频，Laravel 自动包装成标准 WAV 文件（`audio/wav`），以便浏览器和播放器可以直接播放。

<a name="storing-audio"></a>
### 保存音频

使用`.Store(ctx, directory, opts...)`或`.StoreAs(ctx, directory, name, opts...)`将生成的音频存储在应用的[存储磁盘](filesystem.md)中。通过`ai.Disk(...)`写入指定磁盘，如`public`或`s3`。如果`name`省略文件扩展名，Laravel 将使用音频的 MIME 类型来选择一种。你可以通过`audio.Extension()`查看分机：

```go
audio, err := ai.Audio("Thanks for subscribing.").Female().Run(r)
if err != nil {
	return web.Fail(err)
}

path, err := audio.Store(r, "announcements")
if err != nil {
	return web.Fail(err)
}

publicPath, err := audio.StoreAs(
	r,
	"announcements",
	"welcome.mp3",
	ai.Disk("public"),
)
```

<a name="transcriptions"></a>
## 语音转写

`ai.Transcribe`助手使用`openai`、`gemini`、`eleven`或任何`OpenAICompatible`服务商将语音音频转换为文本。例如，播客或会议处理者可以接受上传的录音并直接使用`ai.TranscribeUpload`进行转写：

```go
// handlers/voice_notes.go
package handlers

import (
	"go.laravel.com/ai"
	"go.laravel.com/validation"
	"go.laravel.com/validation/rule"
	"go.laravel.com/web"
)

type VoiceNoteInput struct {
	Recording *web.Upload `json:"recording"`
}

func (f *VoiceNoteInput) Rules() validation.Rules {
	return validation.For(f,
		rule.Field(&f.Recording, rule.Required),
	)
}

func TranscribeVoiceNote(r *web.Request) *web.Response {
	in, err := r.Validate[VoiceNoteInput]()
	if err != nil {
		return web.Fail(err)
	}

	transcript, err := ai.TranscribeUpload(in.Recording).Run(r)
	if err != nil {
		return web.Fail(err)
	}

	return web.JSON(map[string]string{
		"text": transcript.Text,
	})
}
```

检查`transcript.Usage`报告的 Token 计数和可选的音频持续时间（`transcript.Usage.AudioSeconds`）以及`transcript.Provider`和`transcript.Model`。

<a name="transcribing-audio"></a>
### 转写音频

传递任意`ai.Attachment`到`ai.Transcribe`，包括存储中的文件、本地路径、原始字节或远程 URL。当你预先知道口语时，使用 ISO-639-1 语言代码链接`.Language(...)`以提高准确性：

```go
transcript, err := ai.Transcribe(ai.FromStorage("recordings/call.mp3")).
	Language("en").
	Timeout(60 * time.Second).
	Run(r)
```

用`.Provider(...)`和`.Model(...)`覆盖服务商或模型，或者调用`.Failover(...)`在服务商不可用时自动回退。

<a name="speaker-diarization"></a>
### 区分说话人

当录音包含多个声音时，链接`.Diarize()`以接收带时间戳的片段，识别每个短语的发言者。迭代`transcript.Segments`来读取每个`ai.TranscriptionSegment`：

```go
transcript, err := ai.Transcribe(ai.FromStorage("meetings/standup.mp3")).
	Diarize().
	Provider(ai.Provider("gemini")).
	Run(r)
if err != nil {
	return web.Fail(err)
}

for _, segment := range transcript.Segments {
	fmt.Printf(
		"[%.1fs - %.1fs] %s: %s\n",
		segment.StartSeconds,
		segment.EndSeconds,
		segment.Speaker,
		segment.Text,
	)
}
```

Gemini（`gemini-3.5-transcribe`）和 ElevenLabs（`scribe_v2`）在其默认模型上支持说话人区分。在 OpenAI 上，在没有显式`.Model(...)`的情况下调用`.Diarize()`会自动选择`gpt-4o-transcribe-diarize`，因为 OpenAI 的默认`gpt-transcribe`模型不支持二值化。说话者标识符（`segment.Speaker`）反映了每个服务商的格式（例如`"A"`、`"spk:0"`或`"speaker_0"`）：

```go
transcript, err := ai.TranscribeUpload(recording).
	Diarize().
	Provider(ai.Provider("openai")).
	Model("gpt-4o-transcribe-diarize").
	Run(r)
```

<a name="embeddings"></a>
## 向量嵌入

向量嵌入将文本、图像、音频和文档转换为密集的数字数组，以捕获语义含义，为语义搜索、推荐和检索增强生成 (RAG) 提供支持。你可以为单个输入或数千个块生成嵌入，自动缓存它们，将它们存储在 PostgreSQL 或 MariaDB 向量列中，并直接从查询或智能体中搜索它们。

<a name="generating-embeddings"></a>
### 生成嵌入向量

当你需要单个向量时，调用`ai.Embed`并针对请求上下文运行它。返回的`*ai.EmbeddingResponse`包含`Embedding`（`db.Vector`的别名）、`Usage`、`Provider`、`Model`和`Cached`，因此可以将`res.Embedding`直接存储在[向量列](#querying-embeddings)中：

```go
// handlers/documents.go
package handlers

import (
	"go.laravel.com/ai"
	"go.laravel.com/db"
	"go.laravel.com/web"
)

func StoreDocument(r *web.Request) *web.Response {
	res, err := ai.Embed("Napa Valley has great wine.").
		Dimensions(1536).
		ForDocument().
		Cache().
		Run(r)
	if err != nil {
		return web.Fail(err)
	}

	err = db.Table("documents").Insert(r, db.Values{
		"title":     "Napa Valley Guide",
		"content":   "Napa Valley has great wine.",
		"published": true,
		"embedding": res.Embedding,
	})
	if err != nil {
		return web.Fail(err)
	}

	return web.Created(nil)
}
```

<a name="embedding-multiple-inputs"></a>
#### 为多个输入生成嵌入向量

当你一次索引多个段落或文档时，将字符串传递给`ai.Embeddings`。Laravel 将它们一起发送并返回一个`*ai.EmbeddingsResponse`，其`Embeddings`切片与你的输入顺序匹配（`CacheHits`报告从缓存提供了多少输入）：

```go
res, err := ai.Embeddings(
	"Napa Valley has great wine.",
	"Laravel is a Go web framework.",
).
	Dimensions(1536).
	Provider(ai.Provider("openai")).
	Model("text-embedding-3-small").
	Run(r)
if err != nil {
	return web.Fail(err)
}

for _, embedding := range res.Embeddings {
	// Store each vector alongside its document...
	_ = embedding
}
```

<a name="document-and-query-hints"></a>
#### 文档和查询提示

索引文章进行搜索时，在文章上调用`ForDocument()`，在搜索词上调用`ForQuery()`。Gemini 和 Amazon Nova 等模型使用此提示词来区分索引内容和搜索查询：

```go
docEmbedding, err := ai.Embed("Napa Valley has great wine.").
	ForDocument().
	Run(r)

queryEmbedding, err := ai.Embed("best wineries in Napa").
	ForQuery().
	Run(r)
```

如果你按主题对文章进行分组而不是搜索它们，请告诉 Gemini 你打算如何使用`Purpose`的嵌入：

```go
articles, err := ai.Embeddings("Growing wine grapes", "Choosing a vineyard").
	Provider(ai.Provider("gemini")).
	Purpose(ai.PurposeClustering).
	Run(r)
```

<a name="per-request-embedding-options"></a>
#### 为单次请求指定服务商和选项

如果你的客户提供自己的 API 密钥，请为单个请求配置服务商。你还可以设置超时、HTTP 消息头和服务商选项：

```go
res, err := ai.Embed("Summarize quarterly revenue trends.").
	Provider(ai.OpenAI(tenant.OpenAIKey)).
	Timeout(30 * time.Second).
	Header("X-Tenant-Id", "acme").
	ProviderOption("openai", "user", "user-42").
	Run(r)
```

<a name="openai-compatible-embedding-endpoints"></a>
#### 兼容 OpenAI 的接口

对于 OpenAI 兼容的端点，例如 LM Studio、vLLM、Mistral 或 OpenRouter，请通过`.Model(...)`传递`ai.OpenAICompatible(...)`（或通过`config.AIOpenAICompatible`配置`config.AI.Ollama`）。如果你未设置`EmbeddingDimensions`并省略`.Dimensions(...)`，则 Laravel 将省略`dimensions`参数，因此端点将使用模型的原始尺寸：

```go
res, err := ai.Embed("Index this product description.").
	Provider(ai.OpenAICompatible("http://localhost:1234/v1", "")).
	Model("text-embedding-qwen3-embedding-0.6b").
	Dimensions(1024).
	Run(r)
```

> [!NOTE]
> Anthropic 不提供嵌入端点，因此即使`AI_PROVIDER`为`anthropic`，`AI_EMBEDDINGS_PROVIDER`默认为`laravel-cloud`。将`AI_EMBEDDINGS_PROVIDER`设置为`laravel-cloud`、`openai`、`gemini`、`ollama`或`.env`中的其他支持嵌入的服务商。嵌入也拒绝`ai.Failover(...)`，因为来自不同嵌入模型的向量存在于不兼容的向量空间中。

<a name="multimodal-embeddings"></a>
### 多模态嵌入

多模态嵌入让你可以使用纯文本搜索照片、音频和视频，即使文件没有标题或转写文本也是如此。Laravel Cloud（默认使用`amazon/nova-2-multimodal-embeddings`）和 Gemini（`gemini-embedding-2`）都支持多模态嵌入。

例如，使用`ai.EmbedAttachment`嵌入存储中的照片（或使用`ai.EmbedUpload`的 HTTP 上传），将其向量存储在数据库中，然后使用纯文本搜索照片：

```go
// Embed and store a photo...
res, err := ai.EmbedAttachment(ai.FromStorage("vineyard.jpg")).
	ForDocument().
	Run(r)
if err != nil {
	return web.Fail(err)
}

err = db.Table("photos").Insert(r, db.Values{
	"path":      "vineyard.jpg",
	"embedding": res.Embedding,
})
if err != nil {
	return web.Fail(err)
}

// Later, find matching photos using plain text...
photos, err := db.Table("photos").
	WhereVectorSimilarTo("embedding", "Grapevines at sunset", 0.5).
	Limit(10).
	Get[Photo](r)
```

你还可以通过为每个附件链接`.Input(...)`来在单个批次中混合文本和媒体文件。Laravel 按照你提供的顺序为每个项目返回一个单独的向量：

```go
batch, err := ai.Embeddings("A vineyard at sunset.").
	Input(ai.FromStorage("vineyard.jpg")).
	Input(ai.FromPath("resources/interview.wav")).
	Input(ai.FromPath("resources/tour.mp4")).
	Provider(ai.Provider("laravel-cloud")).
	Run(r)
if err != nil {
	return web.Fail(err)
}

for _, embedding := range batch.Embeddings {
	// Store each vector alongside its item...
	_ = embedding
}
```

Gemini 的`gemini-embedding-2`模型也支持 PDF，并且可以使用`ai.MultimodalEmbedding`将照片及其标题组合成单个向量：

```go
joint, err := ai.EmbedInput(ai.MultimodalEmbedding(
	"A vineyard at sunset.",
	ai.FromStorage("vineyard.jpg"),
)).
	Provider(ai.Provider("gemini")).
	Run(r)
```

请求运行时会读取本地和存储的文件，当启用[embedding caching](#caching-embeddings)时，它们的内容会哈希到缓存键中。

> [!NOTE]
> 在 Laravel Cloud 上，从字节、本地路径或存储磁盘而不是远程 URL 传递附件，将音频和视频片段保持在 30 秒或以下，如果批量编码文件超过 10 MiB，则使用[smaller batches](#batching-and-streaming)。

<a name="querying-embeddings"></a>
### 查询嵌入向量

你可以将嵌入存储在 PostgreSQL 上的[向量列](schema.md#vector-columns)或 MariaDB 11.7 及更高版本中。如果你使用 PostgreSQL，请在创建表之前在你的服务器上安装`pgvector`并启用[迁移](migrations.md)中的扩展。MariaDB 支持不带扩展名的向量。

列的尺寸必须与模型返回的向量匹配。例如，OpenAI 的`text-embedding-3-small`默认返回 1,536 维：

```go
// database/migrations/20260401_create_documents.go
package migrations

import (
	"context"

	"go.laravel.com/db/schema"
)

func createDocumentsTable(ctx context.Context) error {
	if err := schema.EnsureVectorExtension(ctx); err != nil {
		return err
	}

	return schema.Create(ctx, "documents", func(table *schema.Blueprint) {
		table.ID()
		table.String("title")
		table.Text("content")
		table.Boolean("published").Default(false)
		table.Vector("embedding", 1536).Index()
		table.Timestamps()
	})
}
```

> [!NOTE]
> PostgreSQL `pgvector` HNSW 索引（由`.Index()`创建）最多支持 2,000 个维度。Gemini（`gemini-embedding-2`）和 Laravel Cloud（`amazon/nova-2-multimodal-embeddings`）默认为 3,072 维，Laravel Cloud 接受`256`，`384`，`1024`或`3072`维。当在 PostgreSQL 上使用`.Index()`建立索引时，设置`LARAVEL_CLOUD_EMBEDDING_DIMENSIONS=1024`（与`table.Vector("embedding", 1024).Index()`）或`GEMINI_EMBEDDING_DIMENSIONS=1536`（与`table.Vector("embedding", 1536).Index()`），以便写入和向量相似性查询都使用匹配维度。

在结构中将列声明为`ai.Embedding`（或`db.Vector`）：

```go
type Document struct {
	ID        int64        `db:"id" json:"id"`
	Title     string       `db:"title" json:"title"`
	Content   string       `db:"content" json:"content"`
	Published bool         `db:"published" json:"published"`
	Embedding ai.Embedding `db:"embedding" json:"embedding"`
}
```

插入或更新行时，将纯文本扩展包在`db.Embed`中，以便 Laravel 自动嵌入它（插入切片时跨行批处理）：

```go
err := db.Table("documents").Insert(r, db.Values{
	"title":     "Napa Valley Guide",
	"content":   "Napa Valley has great wine.",
	"published": true,
	"embedding": db.Embed("Napa Valley has great wine."),
})
```

将普通搜索短语直接传递到[query builder](queries.md#vector-similarity)或`model.Query`上的`WhereVectorSimilarTo`，以嵌入和缓存带有查询提示词的短语，并通过余弦相似度过滤行：

```go
documents, err := db.Table("documents").
	WhereEq("published", true).
	WhereVectorSimilarTo("embedding", "best wineries in Napa Valley", 0.4).
	Limit(10).
	Get[Document](r)
```

要按紧密程度对所有行进行排序，而没有最小阈值，请将短语直接传递给`OrderByVectorDistance`：

```go
documents, err := db.Table("documents").
	OrderByVectorDistance("embedding", "best wineries in Napa Valley").
	Limit(10).
	Get[Document](r)
```

如果你已经持有向量（`ai.Embedding`、`db.Vector`或`[]float32`），则将其直接传递给`Insert`、`WhereVectorSimilarTo`或`OrderByVectorDistance`。

<a name="similarity-search-tool"></a>
### 相似度搜索工具

由于让智能体通过相似度搜索数据库表是常见的需求，Laravel 包含内置的`ai.SimilaritySearch[T]`工具（默认名称为`"similarity_search"`），因此你不必自己编写自定义查询工具。将表名和向量列传递给`ai.SimilaritySearch[Document]("documents", "embedding")`，工具将匹配的记录返回给智能体，并从 JSON 中剥离向量列。

使用`.Query(...)`限制智能体可以读取哪些记录，例如将结果限制为已发表的文章，并可以选择覆盖`.Name(...)`、`.Provider(...)`、`.Model(...)`或`.Dimensions(...)`：

```go
// agents/docs.go
package agents

import (
	"go.laravel.com/ai"
	"go.laravel.com/db"
)

var DocsAgent = ai.Agent("docs").
	Model(ai.Balanced).
	Instructions("Answer questions using the documentation search tool.").
	Tools(
		ai.SimilaritySearch[Document]("documents", "embedding").
			MinSimilarity(0.5).
			Limit(10).
			Query(func(q *db.Query) *db.Query {
				return q.WhereEq("published", true)
			}).
			Description("Search published documentation articles."),
	)
```

如果你想选择智能体接收哪些字段或自定义查询流程，请传递回调给`ai.SimilaritySearchUsing`：

```go
search := ai.SimilaritySearchUsing(
	"search_docs",
	"Find published articles to recommend.",
	func(ctx context.Context, query string) ([]string, error) {
		return db.Table("documents").
			WhereEq("published", true).
			WhereVectorSimilarTo("embedding", query, 0.5).
			Limit(5).
			Pluck[string](ctx, "title")
	},
)

reply, err := ai.Prompt("Which articles cover Redis configuration?").
	Instructions("Answer questions about our docs.").
	Tools(search).
	Run(r)
```

<a name="caching-embeddings"></a>
### 缓存嵌入向量

重复嵌入相同的查询或未更改的段落会浪费延迟和 API 支出。通过`.env`中的环境变量启用全局嵌入缓存：

```env
AI_EMBEDDINGS_CACHE=true
AI_EMBEDDINGS_CACHE_STORE=redis
AI_EMBEDDINGS_CACHE_INDIVIDUALLY=true
```

启用缓存后，默认情况下嵌入会在从服务商、模型、维度、用途、服务商选项和输入内容派生的密钥下存储 30 天（不包括每个请求的 HTTP 消息头）。使用`AI_EMBEDDINGS_CACHE_INDIVIDUALLY=true`（默认值），批次中的每个输入都缓存在自己的密钥下：如果批次包含你已经嵌入的输入，Laravel 在一次往返中从缓存加载这些命中，仅向服务商请求缓存未命中，并将最终向量缝合回原始顺序。

你还可以为单次调用启用缓存，选择自定义 TTL 或缓存存储，或者在全局缓存打开时选择退出：

```go
// Cache with the default 30-day TTL...
cached, err := ai.Embeddings("Napa Valley has great wine.").
	Cache().
	Run(r)

// Cache for a custom duration on a specific cache store...
query, err := ai.Embed("best wineries in Napa Valley").
	CacheFor(time.Hour).
	CacheStore("redis").
	Run(r)

// Bypass caching when global caching is enabled...
fresh, err := ai.Embed("live breaking update").
	WithoutCache().
	Run(r)
```

<a name="batching-and-streaming"></a>
### 批处理与流式传输

当你一次生成数百或数千个嵌入时，例如在[排队任务](queues.md)或控制台命令中回填表格时，Laravel 会自动拆分大批次以保持在每个服务商的每个请求限制之内（Laravel Cloud 上有 96 个输入，Gemini 上有 100 个输入，OpenAI 上有 2,048 个输入）。链接`Batch`和`Concurrency`并行发送较小的块，同时保持返回的向量保持原始顺序：

```go
res, err := ai.Embeddings(documentChunks...).
	Batch(256).
	Concurrency(4).
	Run(ctx)
```

Laravel 默认情况下还会对单个批次内的相同输入进行重复数据删除，将每个唯一输入嵌入一次并将向量扇出到每个匹配位置。如果你希望逐字发送每个元素，请通过`.Deduplicate(false)`。

当索引大型数据集时，调用`Stream(ctx)`在每个批次完成后立即对其进行持久化，而不是等待每个块完成。由于并发批次可能会无序完成，因此每个`ai.EmbeddingBatch`都包含其第一个输入的`Offset`，因此你可以将每个向量匹配回其原始记录：

```go
docs, err := db.Table("documents").Get[Document](ctx)
if err != nil {
	return err
}

contents := make([]string, len(docs))
for i, doc := range docs {
	contents[i] = doc.Content
}

for chunk, err := range ai.Embeddings(contents...).Batch(256).Concurrency(4).Stream(ctx) {
	if err != nil {
		return err
	}

	for i, embedding := range chunk.Embeddings {
		doc := docs[chunk.Offset+i]

		_, err := db.Table("documents").
			WhereEq("id", doc.ID).
			Update(ctx, db.Values{"embedding": embedding})
		if err != nil {
			return err
		}
	}
}
```

由于`ai.Embedding`、`ai.EmbeddingResponse`和`ai.EmbeddingsResponse`干净地序列化为 JSON，你还可以直接从持久的[工作流](workflows.md)步骤返回嵌入，因此重试永远不会重新计费已完成的嵌入工作。

<a name="classification"></a>
## 分类

当你的应用需要快速路由、垃圾邮件过滤、审核或分类决策时，提示词聊天模型和解析散文会增加延迟和脆弱性。分类模型根据键入的问题评估文本、结构化 JSON 或图像，并直接返回校准概率。

Laravel 默认通过`laravel-cloud`（`cloudflare/clef-2`）路由分类调用，也支持 TypeSafe（`jev-1.14.0`）和 GoogleGemini（`gemini-decision-2`）。

<a name="yes-no-decisions"></a>
### 是非判断

要询问有关文本、文件上传或附件的是或否问题，请拨打`ai.Classify`和`.Decide(...)`。调用`.Run(ctx)`返回`*ai.ClassificationResponse[ai.BooleanAnswer]`，其中`Result`给出`Probability`、`Confidence`、`IsTrue()`、`IsFalse()`、`IsTrueAbove(threshold)`、`IsFalseAbove(threshold)`和`IsConfident(threshold)`：

```go
spam, err := ai.Classify(comment.Body).
	Decide("Is this comment spam?").
	Run(r)
if err != nil {
	return web.Fail(err)
}

if spam.Result.IsTrueAbove(0.85) {
	// Hold the comment for moderation...
}
```

当你只需要`bool`返回时，调用`.Bool(ctx)`（带有可选的`.Threshold(...)`和`.IfTrue(...)`/`.IfFalse(...)`条件），或使用`ai.Decide`简写作为默认的`0.5`阈值：

```go
isSpam, err := ai.Classify(comment.Body).
	Decide("Is this comment spam?").
	Threshold(0.85).
	Bool(r)

isUrgent, err := ai.Decide(r, "Is this message urgent?", ticket.Body)
```

<a name="choosing-an-option"></a>
### 选择选项

要将输入分类为多个类别之一，请在`ai.Classify`上调用`.Choose(...)`。运行它返回`*ai.ClassificationResponse[ai.ChoiceAnswer]`，其`Result`公开获胜的`Choice`，其`Probability`，`Confidence`，`IsConfident(threshold)`和`ProbabilityOf(key)`：

```go
team, err := ai.Classify(ticket.Body).
	Choose("Which team should handle this?", "billing", "shipping", "technical").
	Run(r)
if err != nil {
	return web.Fail(err)
}

// team.Result.Choice                  -> "shipping"
// team.Result.Probability             -> 0.94
// prob, ok := team.Result.ProbabilityOf("billing")
```

分类为一片领域结构并直接接收获胜项目，调用`ai.ChooseFrom`：

```go
department, matched, err := ai.ChooseFrom(
	departments,
	"Which department should handle this?",
	ticket.Body,
	func(d Department) string { return d.Name },
).
	Describe(func(d Department) string { return d.Description }).
	Threshold(0.8).
	Run(r)
if err != nil {
	return web.Fail(err)
}

if matched {
	// Assign the ticket to department...
}
```

当设置`.Threshold(...)`并且获胜选项的概率低于阈值时，`matched`为`false`。

<a name="rating-on-a-scale"></a>
### 按量表评分

要按照有序尺度对输入进行评分，请调用带有标记级别的`.Rate(...)`或带有计数的`.RateScale(...)`，例如`5`（这会创建编号级别`"1"`到`"5"`）。返回的`ai.ScoreAnswer`暴露了`Score`（沿着你的有序级别的概率加权位置）、`Normalized()`（缩放为`0.0..1.0`）、`TopLevel()`、`TopLabel()`和`MeetsNormalized(threshold)`：

```go
clarity, err := ai.Classify(draft.Body).
	Rate("How clear are the instructions?", "Unclear", "Adequate", "Crystal clear").
	Run(r)
if err != nil {
	return web.Fail(err)
}

// clarity.Result.Score        -> 1.24 (probability-weighted position across levels 0..2)
// clarity.Result.TopLevel()   -> 1, true
// clarity.Result.TopLabel()   -> "Adequate", true
// clarity.Result.Normalized() -> 0.62

if !clarity.Result.MeetsNormalized(0.7) {
	// Flag the draft for editing...
}
```

<a name="asking-multiple-questions"></a>
### 同时提出多个问题

当你想要针对一个请求中的相同输入评估多个条件时，请将`.Boolean`、`.Choice`和`.Score`问题链接到`ai.Classify`。所有问题一起评估并在`*ai.ClassificationResponse[ai.ClassificationAnswers]`中返回，其中`.Boolean(key)`、`.Choice(key)`和`.Score(key)`返回相同的`BooleanAnswer`、`ChoiceAnswer`和`ScoreAnswer`类型：

```go
res, err := ai.Classify(ticket.Body).
	Boolean("is_urgent", "Does this message convey urgency?").
	Choice(
		"department",
		"Which team should handle this?",
		ai.Option("billing", "Payments, invoicing, and refunds"),
		ai.Option("shipping", "Damaged, missing, or delayed deliveries"),
		ai.Option("technical", "Bugs, outages, and API errors"),
	).
	Score(
		"frustration",
		"How frustrated is the customer?",
		"Calm, stating facts",
		"Frustrated but civil",
		"Very angry",
	).
	Run(r)
if err != nil {
	return web.Fail(err)
}

urgent, err := res.Boolean("is_urgent")
if err == nil && urgent.IsTrueAbove(0.8) {
	// Escalate immediately...
}

department, err := res.Choice("department")
frustration, err := res.Score("frustration")
```

如果你的选择选项不需要说明，请使用`.ChoiceKeys(...)`，并使用`.ScoreScale(key, question, 5)`创建编号级别（`"1"`至`"5"`）：

```go
res, err := ai.Classify(draft.Body).
	ChoiceKeys("format", "What kind of article is this?", "tutorial", "announcement", "opinion").
	ScoreScale("actionability", "How actionable are the steps?", 5).
	Run(r)
```

如果你从数据库或配置动态构建问题，请将由`ai.BooleanQuestion`、`ai.ChoiceQuestion`和`ai.ScoreQuestion`构建的`ai.Question`值传递给`.Questions(...)`。

<a name="typed-classification-structs"></a>
### 带类型的分类结构体

当你在处理函数或任务中对同一域对象进行分类时，手动查找字符串键会留下拼写错误的空间。定义一个带有`ask:"..."`和`ai:"..."`标签的结构体并调用`ai.ClassifyAs[T]`：

```go
type TicketTriage struct {
	IsUrgent    bool            `json:"is_urgent" ask:"Does this message convey urgency?" ai:"threshold=0.8"`
	Department  ai.ChoiceAnswer `json:"department" ask:"Which team should handle this ticket?" ai:"options=billing|shipping|technical_support"`
	Frustration ai.ScoreAnswer  `json:"frustration" ask:"How frustrated is the customer?" ai:"levels=Calm|Frustrated|Very angry"`
}

triage, err := ai.ClassifyAs[TicketTriage](ticket.Body).Run(r)
if err != nil {
	return web.Fail(err)
}

switch triage.Result.Department.Choice {
case "shipping":
	if triage.Result.IsUrgent {
		// Page the fulfillment team...
	}
case "billing":
	// Route to billing...
default:
	// Add to the standard queue...
}
```

结构体字段支持`bool`或`ai.BooleanAnswer`（可选`threshold=0.8`），`string`或`ai.ChoiceAnswer`（可选`options=a|b|c`），以及`float64`或`ai.ScoreAnswer`（可选`levels=Low|Medium|High`或`scale=5`）。

<a name="multimodal-and-structured-inputs"></a>
### 多模态与结构化输入

分类模型可以评估结构化 JSON 记录和媒体附件以及纯文本。调用`ai.ClassifyJSON(value)`进行结构化记录，或将`.Context(value)`和`.Attach(...)`链接到`ai.Classify`（或直接从`ai.ClassifyUpload`上传文件开始）：

```go
review, err := ai.Classify(listing.Description).
	Context(map[string]any{
		"price":           listing.Price,
		"seller_verified": seller.Verified,
	}).
	Attach(ai.FromStorage(listing.PhotoPath)).
	Boolean("matches_photo", "Does the photo match the item description?").
	Boolean("policy_violation", "Does the listing violate marketplace rules?").
	Run(r)
```

CloudflareClef 2 和 TypeSafeJev 每个请求最多接受 32 个图像附件。Clef 2 接受 PNG、JPEG 和 WebP 图像，并且需要文本或结构化数据。Google Gemini 的决策模型接受图像、音频、视频和 PDF 附件。

<a name="classification-providers-and-failover"></a>
### 分类服务商与故障转移

使用`.Provider(...)`和`.Model(...)`覆盖任何分类调用上的服务商或模型，或者调用`.Failover(...)`在服务商受到速率限制或不可用时自动回退：

```go
res, err := ai.Classify(ticket.Body).
	Decide("Is this an active outage?").
	Failover(ai.Provider("laravel-cloud"), ai.Provider("gemini")).
	Timeout(5 * time.Second).
	Run(r)

direct, err := ai.Classify(ticket.Body).
	Decide("Is this an active outage?").
	Provider(ai.TypeSafe(user.TypeSafeKey)).
	Run(r)
```

<a name="events-and-tracing"></a>
## 事件与链路追踪

Laravel 在每个 AI 调用中调度输入[事件](events.md)，这样你就可以记录使用情况、向客户计费或对服务商故障转移发出警报，而不会弄乱智能体定义：

- `ai.Prompting`、`ai.Prompted`、`ai.PromptFailed`在每个智能体周围开火，或者用`Agent`、`Provider`、`Model`、`Usage`、`Steps`、停止原因或`Err`、`Duration`提示词运行。
- `ai.StepStarting`和`ai.StepFinished`围绕每个模型步骤进行触发。
- `ai.ToolCalling`、`ai.ToolCalled`和`ai.ToolFailed`围绕每个本地工具执行触发，携带`Tool`、`CallID`和`Duration`（失败时加上`Err`）。
- `ai.ProviderFailed`每当服务商尝试出错时触发，包括在故障转移到备份服务商之前。
- `ai.ApprovalRequested` 当本轮对话暂停等待人工工具审批时触发。
- `ai.GeneratingImage`、`ai.ImageGenerated`、`ai.ImageFailed`围绕图像生成，携带`Provider`、`Model`、`ImageCount`、`Usage`（`ImageUsage`）。
- `ai.GeneratingAudio`、`ai.AudioGenerated`、`ai.AudioFailed`围绕音频生成，携带`Provider`、`Model`、`MimeType`、`ByteLen`、`Usage`。
- `ai.GeneratingTranscription`、`ai.TranscriptionGenerated`、`ai.TranscriptionFailed`围绕转写火，携带`Provider`、`Model`、`SegmentCount`、`Usage`（`TranscriptionUsage`）。
- `ai.GeneratingEmbeddings`、`ai.EmbeddingsGenerated`、`ai.EmbeddingsFailed`围绕嵌入生成，携带`InputCount`、`Dimensions`、`Usage`、`CacheHits`、`CacheMisses`。
- `ai.Classifying`、`ai.Classified`、`ai.ClassificationFailed`围绕分类火，携带`Provider`、`Model`、`QuestionCount`、`Usage`。

当 OpenTelemetry[追踪](tracing.md)启用时，Laravel 创建`ai.agent.run`、`ai.step`、`ai.tool.execute`、`laravel.ai.image`、`laravel.ai.audio`、`laravel.ai.transcribe`、`ai.embed`和`laravel.ai.classify`标记为`gen_ai.*`属性的跨度，同时将提示词内容和原始错误主体保留在跨度属性之外。

<a name="testing"></a>
## 测试

使用`aitest`包在任何`laraveltest.Client`上安装 AI 赝品，以测试提示词、智能体、工具、结构化输出、批准、流媒体、图像、音频、转写、嵌入、分类和故障转移，而无需进行真正的网络调用。

<a name="testing-agents"></a>
### 测试智能体

使用`fake.Respond(...)`对脚本化答复进行排队，调用`fake.PreventStrayPrompts()`，以便意外的模型请求大声失败，并对发送的内容进行断言（`AssertPromptedCount`计算各个模型步骤，因此调用工具一次然后回答的运行计为 2）：

```go
func TestTicketSummary(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.New(client).PreventStrayPrompts()

	fake.Respond(aitest.Text("Customer requested a billing receipt."))

	client.PostJSON("/tickets/42/summarize", map[string]any{
		"body": "Could you resend my invoice from March?",
	}).AssertOK().AssertJSON(map[string]any{
		"summary": "Customer requested a billing receipt.",
	})

	fake.AssertPromptedCount(1)
	fake.AssertPromptedText("resend my invoice")
}
```

对于自定义断言，将谓词传递给`fake.AssertPrompted(fn)`或`fake.AssertNotPrompted(fn)`。每个回调都会收到一个`aitest.RecordedRequest`，显示`Agent`、`Provider`、`Request`和`LastUserText()`。你还可以使用`fake.AssertNothingPrompted()`验证是否根本没有提示词运行。

对于结构化输出智能体，将 Go 结构传递给`aitest.Structured(value)`：

```go
fake.Respond(aitest.Structured(TicketTriage{
	Category: "billing",
	Priority: 2,
	Summary:  "Customer requested a duplicate invoice copy.",
	Tags:     []string{"invoice"},
}))
```

<a name="scripting-multi-step-tool-runs"></a>
#### 预设多步工具调用

用`aitest.Call(toolName, args)`对工具调用步骤进行排队，后跟模型的最终答案。你真正的 Go 工具处理函数在测试期间执行，包括数据库查询和批准检查：

```go
fake.Respond(
	aitest.Call("lookup_order", map[string]any{"order_id": "ord_1042"}),
	aitest.Text("Order ord_1042 shipped yesterday."),
)

res, err := agents.OrderAgent.Prompt("Where is ord_1042?").Run(client.Context())
fake.AssertToolCalled("lookup_order")
```

使用`fake.AssertAgentToolCalled("order-agent", "lookup_order")`将断言范围限定为一名智能体，当你需要确定性调用 ID 来测试批准恢复时，请使用`aitest.Reply{}.CallWithID("call_1", "issue_refund", args)`。

<a name="faking-specific-agents-and-providers"></a>
#### 模拟指定智能体和服务商

使用`aitest.ForAgent(fake, agent, replies...)`或`fake.For("agent-name", replies...)`对特定座席进行预设回复。要测试服务商故障转移，请使用`fake.ForProvider(name, replies...)`和错误辅助函数（`aitest.RateLimited()`、`aitest.Overloaded()`、`aitest.InsufficientCredits()`或`aitest.Fail(err)`）编写每个服务商响应的脚本：

```go
fake.ForProvider("anthropic", aitest.RateLimited())
fake.ForProvider("openai", aitest.Text("Answered by fallback provider."))

res, err := ai.Prompt("Hello").
	Failover(ai.Provider("anthropic"), ai.Provider("openai")).
	Run(client.Context())
```

要根据传入请求动态计算回复，请使用`fake.RespondFunc`注册回调：

```go
fake.RespondFunc(func(req aitest.RecordedRequest) (aitest.Reply, error) {
	if strings.Contains(req.LastUserText(), "refund") {
		return aitest.Text("Please contact billing for refunds."), nil
	}
	return aitest.Text("How can I help?"), nil
})
```

<a name="testing-images"></a>
### 测试图像生成

在测试中调用`aitest.FakeImages(client)`拦截`ai.Image`调用。默认情况下，每次调用都会返回一个有效的 1x1 PNG 图像，因此存储或转发字节的处理函数可以继续工作，而无需命中实时服务商：

```go
func TestPostCoverGeneration(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeImages(client)

	client.PostJSON("/posts/42/cover", map[string]any{
		"prompt": "A sunrise over coastal cliffs",
	}).AssertOK()

	fake.AssertGenerated(func(req aitest.RecordedImage) bool {
		return req.Contains("sunrise") && req.IsLandscape()
	})
	fake.AssertGeneratedTimes(1)
	fake.AssertNotGenerated(func(req aitest.RecordedImage) bool {
		return req.Contains("night")
	})
}
```

传递给`AssertGenerated`的回调接收`aitest.RecordedImage`，暴露`Prompt`、`Size`、`Quality`、`Attachments`、`Mask`、`Provider`和`Model`，以及`Contains(...)`、`IsSquare()`、`IsLandscape()`和`IsPortrait()`。

当测试需要特定图像字节或想要拒绝任何未预设的调用（禁用默认的 1x1 PNG 回复）时，队列回复`.Respond(bytes)`、`.RespondImages(...)`或`.RespondFunc(...)`，并链`.PreventStray()`：

```go
fake := aitest.FakeImages(client).
	Respond([]byte("fake-png-bytes")).
	PreventStray()
```

你还可以断言`fake.AssertNothingGenerated()`没有生成图像。

<a name="testing-audio"></a>
### 测试音频生成

在测试中调用`aitest.FakeAudio(client)`拦截`ai.Audio`调用。默认情况下，每次调用都会返回占位符`audio/mpeg`字节，因此存储或返回音频的处理函数无需访问实时服务商即可工作：

```go
func TestArticleNarration(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeAudio(client)

	client.PostJSON("/articles/7/narrate", map[string]any{
		"voice": "female",
	}).AssertOK()

	fake.AssertGenerated(func(req aitest.RecordedAudio) bool {
		return req.Contains("Laravel") && req.IsFemale()
	})
	fake.AssertGeneratedTimes(1)
}
```

传递给`AssertGenerated`的回调接收`aitest.RecordedAudio`，暴露`Text`、`Voice`、`Instructions`、`Provider`和`Model`，以及`Contains(...)`、`IsFemale()`和`IsMale()`。

当测试需要特定的音频字节或想要拒绝任何未预设的调用（禁用默认占位符回复）时，队列回复`.Respond(bytes)`、`.RespondWithMime(bytes, mime)`或`.RespondFunc(...)`，并链`.PreventStray()`：

```go
fake := aitest.FakeAudio(client).
	Respond([]byte("fake-mp3-bytes")).
	PreventStray()
```

你还可以用`fake.AssertNothingGenerated()`断言没有生成音频，或者用`fake.AssertNotGenerated(...)`检查是否没有调用与谓词匹配。

<a name="testing-transcriptions"></a>
### 测试语音转写

在测试中调用`aitest.FakeTranscriptions(client)`拦截`ai.Transcribe`调用。默认情况下，每次调用都会返回占位符转写文本，因此你的测试永远不会到达实时服务商：

```go
func TestVoiceNoteTranscription(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeTranscriptions(client)

	client.Upload("/voice-notes", nil, webtest.File{
		Field:   "recording",
		Name:    "note.wav",
		Content: []byte("RIFF....WAVE"),
	}).AssertCreated()

	fake.AssertGenerated(func(req aitest.RecordedTranscription) bool {
		return req.Language == "en" && req.IsDiarized()
	})
	fake.AssertGeneratedTimes(1)
}
```

传递给`AssertGenerated`的回调接收`aitest.RecordedTranscription`，暴露`Audio`、`Language`、`Diarized`（或`IsDiarized()`）、`Provider`和`Model`。

当测试需要特定的转写文本、明确的说话者片段或严格的调用匹配时，请使用`.Respond(text)`、`.RespondSegments(text, segments...)`或`.RespondFunc(...)`以及链`.PreventStray()`：

```go
fake := aitest.FakeTranscriptions(client).
	RespondSegments(
		"Ship the release tomorrow.",
		ai.TranscriptionSegment{
			Text:         "Ship the release tomorrow.",
			Speaker:      "Speaker 1",
			StartSeconds: 0.0,
			EndSeconds:   2.4,
		},
	).
	PreventStray()
```

你还可以断言没有转写与`fake.AssertNothingGenerated()`一起运行，或者验证没有调用与`fake.AssertNotGenerated(...)`的条件匹配。

<a name="testing-embeddings"></a>
### 测试向量嵌入

调用`aitest.FakeEmbeddings(client)`拦截测试中的`ai.Embed`、`ai.Embeddings`和向量相似度查询。模拟的返回与请求的维度匹配的确定性向量，并使用自己的内存缓存，因此你的测试永远不会到达实时服务商：

```go
func TestPublishingArticleGeneratesEmbedding(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeEmbeddings(client)

	client.PostJSON("/articles", map[string]any{
		"title":   "Napa Valley Guide",
		"content": "Napa Valley has great wine.",
	}).AssertCreated()

	fake.AssertGenerated(func(req aitest.RecordedEmbedding) bool {
		return req.Contains("Napa Valley") && req.Dimensions == 1536
	})
	fake.AssertGeneratedTimes(1)
	fake.AssertNotGenerated(func(req aitest.RecordedEmbedding) bool {
		return req.Contains("Other")
	})
}
```

传递给`AssertGenerated`的回调接收`aitest.RecordedEmbedding`，暴露`Inputs`、`Dimensions`、`Purpose`、`Provider`和`Model`，以及`Contains(...)`和`Texts()`。你还可以使用`aitest.FakeEmbedding(1536)`或`aitest.FakeEmbeddingFor("doc-1", 1536)`生成用于播种数据库行的确定性单位向量，并使用`fake.AssertNothingGenerated()`断言没有生成嵌入。

<a name="testing-classification"></a>
### 测试分类

调用`aitest.FakeClassification(client)`来拦截测试中的分类调用。对于单问题调用（`Decide`、`Choose`和`ChooseFrom`），将`bool`、`float64`概率或选择键（`"shipping"`）直接传递给`.Respond(...)`：

```go
func TestSpamCommentsAreHeldForModeration(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeClassification(client).Respond(true)

	client.PostJSON("/comments", map[string]any{
		"body": "Free crypto giveaway, click now!",
	}).AssertCreated()

	fake.AssertClassified(func(req aitest.RecordedClassification) bool {
		return req.Contains("Free crypto")
	})
	fake.AssertClassifiedTimes(1)
}
```

你还可以在`.RespondFunc(...)`中动态计算单个问题的回复，返回任何这些速记值：

```go
fake := aitest.FakeClassification(client).RespondFunc(func(req aitest.RecordedClassification) (any, error) {
	return req.Contains("Free crypto"), nil
})
```

传递给`AssertClassified`的回调接收`aitest.RecordedClassification`，暴露`Input`、`Questions`（每个`ai.Question`，其提示词文本位于`Instructions`）、`Provider`和`Model`，以及`Contains(...)`、`HasQuestion(...)`和`Question(...)`。单题调用使用`"decision"`（`Decide`）、`"choice"`（`Choose`和`ChooseFrom`）、`"score"`（`Rate`和`RateScale`）键。

当来电询问多个问题（或使用`ai.ClassifyAs[T]`）时，将`aitest.NewClassificationReply()`上的`.Boolean(...)`、`.Choice(...)`、`.ChoiceProbabilities(...)`、`.Score(...)`连起来（或回答单个问题则连上`.Decide(...)`、`.Choose(...)`、`.Rate(...)`），并用`.PreventStray()`拒绝意外来电：

```go
func TestUrgentTicketsAreEscalated(t *testing.T) {
	client := laraveltest.New(t, bootstrap.Options())
	fake := aitest.FakeClassification(client).
		Respond(
			aitest.NewClassificationReply().
				Boolean("is_urgent", 0.94).
				Choice("department", "shipping", 0.91).
				Score("frustration", 1.85, 0.05, 0.10, 0.85),
		).
		PreventStray()

	client.PostJSON("/tickets", map[string]any{
		"body": "My order arrived shattered and I need a replacement today.",
	}).AssertCreated()

	fake.AssertClassified(func(req aitest.RecordedClassification) bool {
		return req.Contains("shattered") && req.HasQuestion("is_urgent")
	})
	fake.AssertClassifiedTimes(1)
}
```

如果没有预设回复，模拟对象将返回与每个问题类型匹配的中性默认值，并且你可以断言没有使用`fake.AssertNothingClassified()`运行分类调用。
