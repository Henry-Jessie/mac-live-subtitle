INTERFACE_LANGUAGES = ("en", "zh")
INTERFACE_LANGUAGE_TITLES = ("English", "中文")


SETTINGS_STRINGS = {
    "en": {
        "pane.transcription.title": "Transcription",
        "pane.transcription.description": "DashScope Realtime ASR",
        "pane.translation.title": "Translation",
        "pane.translation.description": (
            "Choose a translation service and output language."
        ),
        "pane.display.title": "Display",
        "pane.display.description": (
            "Adjust the subtitle window, background, and typography."
        ),
        "common.save": "Save",
        "common.advanced": "Advanced",
        "common.advanced_description": "Advanced settings",
        "common.show_advanced": "Show advanced settings",
        "common.hide_advanced": "Hide advanced settings",
        "common.api_access": "API Access",
        "common.api_key": "API Key",
        "common.proxy": "Proxy",
        "common.test_connection": "Test Connection",
        "common.testing": "Testing…",
        "common.show_api_key": "Show API key",
        "common.hide_api_key": "Hide API key",
        "common.remove_key_on_save": (
            "Key will be removed when you save"
        ),
        "common.replace_saved_key": (
            "New key will replace the saved key"
        ),
        "common.save_new_key": "New key will be saved locally",
        "common.enter_api_key": "Enter an API key first.",
        "common.saved_message": (
            "Saved. ASR and translation changes apply on the next start."
        ),
        "common.connected_model": "Connected ({model})",
        "common.refresh": "Refresh",
        "transcription.title": "Realtime Speech Recognition",
        "transcription.china_guide": "China Guide",
        "transcription.international_guide": "International Guide",
        "transcription.china_guide_help": (
            "Open the Alibaba Cloud Model Studio API key guide for China."
        ),
        "transcription.international_guide_help": (
            "Open the international Alibaba Cloud Model Studio API key guide."
        ),
        "transcription.api_key_help": (
            "Stored locally. Use a key from the selected region."
        ),
        "transcription.proxy_help": "Leave blank for a direct connection.",
        "transcription.proxy_tooltip": (
            "Optional HTTP proxy for ASR WebSocket traffic, e.g. http://127.0.0.1:7890."
        ),
        "transcription.region": "Service region",
        "transcription.region_help": (
            "API keys are scoped to a single region."
        ),
        "transcription.region_china": "China (Beijing)",
        "transcription.region_international": (
            "International (Singapore)"
        ),
        "transcription.model_preset": "Recognition model",
        "transcription.model_preset_help": (
            "Choose a DashScope realtime ASR model or enter a custom model ID."
        ),
        "transcription.custom_model_placeholder": "e.g. fun-asr-realtime",
        "asr_preset.qwen-audio-3.1-asr-flash-streaming": (
            "Qwen-Audio 3.1 Flash Streaming (Recommended)"
        ),
        "asr_preset.custom": "Custom model…",
        "asr_preset_help.qwen-audio-3.1-asr-flash-streaming": (
            "qwen-audio-3.1-asr-flash-streaming · Low-latency 30-language "
            "ASR with automatic VAD segmentation."
        ),
        "asr_preset_help.custom": (
            "Enter a DashScope Inference WebSocket (run-task) ASR model ID "
            "(e.g. fun-asr-realtime, paraformer-realtime-v2)."
        ),
        "transcription.language_section": "Audio & Language",
        "transcription.source_language": "Source language",
        "transcription.source_language_help": (
            "Use auto to detect the language, or enter a hint such as zh, "
            "en, or ja."
        ),
        "transcription.semantic_punctuation": (
            "Use semantic punctuation for sentence endings"
        ),
        "transcription.semantic_punctuation_help": (
            "Supported by FunASR models. Qwen-Audio 3.1 Streaming uses VAD "
            "segmentation."
        ),
        "transcription.audio_capture": "Audio capture",
        "transcription.audio_capture_help": (
            "Native needs no setup. Use BlackHole Compatibility after "
            "configuring a Multi-Output Device for protected players such "
            "as Apple TV."
        ),
        "transcription.target_app": "Audio source",
        "transcription.target_app_help": (
            "Capture all system audio or isolate a single running app "
            "(ScreenCaptureKit mode only)."
        ),
        "transcription.target_app_all": "All System Audio",
        "audio.native": "Native System Audio",
        "audio.blackhole": "BlackHole Compatibility",
        "transcription.model": "Model ID",
        "transcription.model_help": "DashScope real-time ASR model identifier.",
        "transcription.workspace_id": "Workspace ID",
        "transcription.workspace_id_help": (
            "Optional Alibaba Cloud workspace ID for dedicated low-latency "
            "maas endpoints. Leave blank to use the shared endpoint."
        ),
        "transcription.vad_model": "VAD profile",
        "transcription.vad_model_help": (
            "Applies to Qwen-Audio 3.1 Streaming. Near-field suits headsets "
            "and studio speech; far-field suits meetings and mixed audio."
        ),
        "vad_model.default": "Provider default",
        "vad_model.far_field_meeting_16k": "Far-field / Meeting (16k)",
        "vad_model.near_meeting_16k": "Near-field / Close mic (16k)",
        "transcription.vocabulary_id": "Hotword ID",
        "transcription.vocabulary_id_help": (
            "Optional DashScope precompiled vocabulary_id for proper nouns."
        ),
        "transcription.maximum_silence": "Maximum silence (ms)",
        "transcription.maximum_silence_help": (
            "Use 0 for the provider default, or 200–6000 ms in VAD mode."
        ),
        "transcription.multi_threshold": "Multi-threshold VAD",
        "transcription.multi_threshold_help": (
            "Helps VAD mode avoid overly long sentences."
        ),
        "translation.title": "Translation",
        "translation.introduction": (
            "Choose a service for translated subtitles."
        ),
        "translation.enable": "Enable translation",
        "translation.enable_help": "Enable translated subtitle output.",
        "translation.service": "Service & Model",
        "translation.provider": "Provider",
        "translation.model_preset.deepseek-flash": (
            "DeepSeek Flash (V4.1-Flash, Recommended)"
        ),
        "translation.model_preset.deepseek-v4-pro": "DeepSeek V4 Pro",
        "translation.model_preset.gemini-helium": (
            "Gemini Helium (Gemini 4 Fast)"
        ),
        "translation.model_preset.custom": "Custom model…",
        "translation.model_preset_help.deepseek-flash": (
            "deepseek-flash · DeepSeek-V4.1-Flash, low latency and low cost "
            "(thinking off by default)."
        ),
        "translation.model_preset_help.deepseek-v4-pro": (
            "deepseek-v4-pro · DeepSeek-V4-Pro for stronger context and "
            "translation quality."
        ),
        "translation.model_preset_help.gemini-helium": (
            "gemini-helium · Fast, high-quality Gemini 4 model using minimal "
            "thinking for low latency."
        ),
        "translation.model_preset_help.custom": (
            "Enter any model ID supported by this provider."
        ),
        "translation.model_preset_help.custom_provider": (
            "Enter the model ID served by your endpoint."
        ),
        "translation.custom_model_placeholder": "Enter model ID",
        "translation.target_language": "Target language",
        "translation.target_language_help": (
            "Language used for translated subtitle output."
        ),
        "translation.api_key_help": "Stored locally on this Mac.",
        "translation.proxy_help": "Leave blank for a direct connection.",
        "translation.proxy_tooltip": (
            "Optional HTTP proxy for translation requests, e.g. http://127.0.0.1:7890."
        ),
        "translation.base_url": "Base URL",
        "translation.base_url_help": "OpenAI-compatible API base URL.",
        "translation.model": "Model",
        "translation.model_help": (
            "Model identifier used by the selected provider."
        ),
        "translation.thinking": "Thinking",
        "translation.thinking_help": (
            "Choose Enabled, Disabled, or Default. Default omits the "
            "thinking parameter."
        ),
        "translation.temperature": "Temperature",
        "translation.temperature_help": (
            "Sampling temperature from 0 to 2."
        ),
        "translation.custom_prompt": "Glossary / context",
        "translation.custom_prompt_help": (
            "Optional domain guidance or glossary terms injected into the "
            "translator prompt (for example, keep acronyms in English)."
        ),
        "translation.custom_prompt_placeholder": (
            "e.g. ML lecture; keep KV Cache, RLHF, LoRA in English"
        ),
        "display.window": "Window",
        "display.always_on_top": "Always on top",
        "display.background_opacity": "Background opacity",
        "display.mode": "Subtitle layout",
        "display.mode_help": (
            "Show both original and translation, translation only, or "
            "original only."
        ),
        "display.show_timestamps": "Show timestamps",
        "display.typography": "Typography",
        "display.original_font": "Original font",
        "display.translated_font": "Translated font",
        "display.preview": "Live preview",
        "display.preview_original": (
            "Mac Live Subtitle captures system audio cleanly."
        ),
        "display.preview_translated": (
            "Mac Live Subtitle 实时捕获系统音频并生成双语字幕。"
        ),
        "display.interface": "Interface",
        "display.settings_language": "Interface language",
        "display.settings_language_help": (
            "Updates Settings, menu bar, and subtitle window immediately."
        ),
        "display_mode.bilingual": "Bilingual (Original + Translation)",
        "display_mode.translated": "Translation Only",
        "display_mode.original": "Original Only",
        "provider.deepseek": "DeepSeek",
        "provider.gemini": "Gemini",
        "provider.custom": "Custom",
        "thinking.false": "Disabled",
        "thinking.true": "Enabled",
        "thinking.auto": "Default",
        "validation.funasr_model": "ASR model is required",
        "validation.funasr_proxy": (
            "ASR proxy must be an HTTP URL such as http://127.0.0.1:7890"
        ),
        "validation.workspace_id": (
            "Workspace ID must contain only letters, digits, and hyphens"
        ),
        "validation.maximum_silence": (
            "Max silence must be an integer: 0 or between 200 and 6000 ms"
        ),
        "validation.translation_base_url": (
            "Base URL is required for Custom provider"
        ),
        "validation.translation_model": "Translation model is required",
        "validation.translation_proxy": (
            "Translation proxy must be an HTTP URL such as "
            "http://127.0.0.1:7890"
        ),
        "validation.target_language": "Target language is required",
        "validation.temperature": "Temperature must be a number between 0 and 2",
        "validation.extra_body": (
            "Translation extra body must be a JSON object"
        ),
        "menu.subtitle_window": "Subtitle Window",
        "menu.unlock_panel": "Unlock Subtitle Window",
        "menu.settings": "Settings…",
        "menu.quit": "Quit",
        "panel.placeholder": "Press play to start live subtitles",
        "panel.placeholder_listening": "Listening for speech…",
        "panel.placeholder_paused": "Paused",
        "panel.state.connecting": "Connecting…",
        "panel.state.paused": "Paused",
        "panel.locked_header": "Locked · Unlock from menu bar",
        "panel.action.start": "Start",
        "panel.action.pause": "Pause",
        "panel.action.resume": "Resume",
        "panel.action.stop": "Stop",
        "panel.action.pin_on": "Keep window on top",
        "panel.action.pin_off": "Allow window behind other windows",
        "panel.action.settings": "Settings",
        "panel.action.display_mode": "Subtitle layout",
        "panel.action.display_mode_disabled": (
            "Enable translation in Settings to switch layout"
        ),
        "panel.action.export": "Export or clear subtitles",
        "panel.action.lock": "Enable click-through (unlock from menu bar)",
        "panel.action.unlock": "Unlock subtitle interaction",
        "panel.action.jump_latest": "Latest",
        "panel.action.open_privacy": "System Settings",
        "panel.export.copy_all": "Copy All Subtitles",
        "panel.export.srt": "Export as SRT…",
        "panel.export.markdown": "Export as Markdown…",
        "panel.export.clear": "Clear Subtitles",
        "panel.export.copied": "Copied to clipboard",
        "panel.export.saved": "Saved to",
        "panel.export.empty": "No subtitles to export",
        "status.starting": "Starting…",
        "status.connecting": "Connecting…",
        "status.connected": "Connected",
        "status.paused": "Paused",
        "status.reconnecting": "Connection lost, reconnecting ({attempt}/{total})…",
        "error.init_prefix": "Initialization failed: ",
        "error.pipeline_prefix": "Pipeline error: ",
        "error.stopped_prefix": "Stopped: ",
        "error.stop_timeout": "Stop timed out after {seconds} seconds",
    },
    "zh": {
        "pane.transcription.title": "识别",
        "pane.transcription.description": "阿里云百炼实时语音识别",
        "pane.translation.title": "翻译",
        "pane.translation.description": "选择翻译服务和输出语言。",
        "pane.display.title": "显示",
        "pane.display.description": "调整字幕窗口、背景与排版样式。",
        "common.save": "保存",
        "common.advanced": "高级设置",
        "common.advanced_description": "高级设置",
        "common.show_advanced": "显示高级设置",
        "common.hide_advanced": "隐藏高级设置",
        "common.api_access": "API 访问",
        "common.api_key": "API Key",
        "common.proxy": "代理",
        "common.test_connection": "测试连接",
        "common.testing": "正在测试…",
        "common.show_api_key": "显示 API Key",
        "common.hide_api_key": "隐藏 API Key",
        "common.remove_key_on_save": "保存后将删除此密钥",
        "common.replace_saved_key": "新密钥将替换已保存的密钥",
        "common.save_new_key": "新密钥将保存在本机",
        "common.enter_api_key": "请先输入 API Key。",
        "common.saved_message": "已保存。识别和翻译设置将在下次启动时生效。",
        "common.connected_model": "已连接（{model}）",
        "common.refresh": "刷新",
        "transcription.title": "实时语音识别",
        "transcription.china_guide": "国内申请教程",
        "transcription.international_guide": "国际申请教程",
        "transcription.china_guide_help": (
            "打开阿里云百炼国内站 API Key 申请文档。"
        ),
        "transcription.international_guide_help": (
            "打开 Alibaba Cloud 国际站 API Key 申请文档。"
        ),
        "transcription.api_key_help": "仅保存在本机。请使用所选区域的 API Key。",
        "transcription.proxy_help": "留空时直连。",
        "transcription.proxy_tooltip": (
            "用于语音识别 WebSocket 的可选 HTTP 代理，例如 http://127.0.0.1:7890。"
        ),
        "transcription.region": "服务区域",
        "transcription.region_help": "不同地域的 API Key 不能混用。",
        "transcription.region_china": "中国（北京）",
        "transcription.region_international": "国际（新加坡）",
        "transcription.model_preset": "识别模型",
        "transcription.model_preset_help": (
            "选择阿里云百炼实时语音识别模型，或输入自定义模型 ID。"
        ),
        "transcription.custom_model_placeholder": "例如：fun-asr-realtime",
        "asr_preset.qwen-audio-3.1-asr-flash-streaming": (
            "Qwen-Audio 3.1 Flash Streaming（推荐）"
        ),
        "asr_preset.custom": "自定义模型…",
        "asr_preset_help.qwen-audio-3.1-asr-flash-streaming": (
            "qwen-audio-3.1-asr-flash-streaming · 30 语种低延迟，采用 VAD 自动分句。"
        ),
        "asr_preset_help.custom": (
            "输入百炼 Inference WebSocket（run-task）实时识别模型 ID"
            "（如 fun-asr-realtime、paraformer-realtime-v2）。"
        ),
        "transcription.language_section": "音频与语言",
        "transcription.source_language": "源语言",
        "transcription.source_language_help": (
            "使用 auto 自动检测，或填写 zh、en、ja 等语言提示。"
        ),
        "transcription.semantic_punctuation": "使用语义标点判断句子结束",
        "transcription.semantic_punctuation_help": (
            "仅 FunASR 系列支持；Qwen-Audio 3.1 Streaming 默认采用 VAD 分句。"
        ),
        "transcription.audio_capture": "音频捕获模式",
        "transcription.audio_capture_help": (
            "原生模式无需配置。Apple TV 等受保护播放器可在配置多输出设备后"
            "使用 BlackHole 兼容模式。"
        ),
        "transcription.target_app": "音频来源",
        "transcription.target_app_help": (
            "捕获全部系统音频，或仅捕获指定运行中的应用（仅原生捕获模式生效）。"
        ),
        "transcription.target_app_all": "全部系统音频",
        "audio.native": "原生系统音频",
        "audio.blackhole": "BlackHole 兼容模式",
        "transcription.model": "模型标识",
        "transcription.model_help": "阿里云百炼实时语音识别模型 ID。",
        "transcription.workspace_id": "工作空间 ID",
        "transcription.workspace_id_help": (
            "可选。填写后自动切换到阿里云专属 maas 域名以提升稳定性；留空使用共享域名。"
        ),
        "transcription.vad_model": "VAD 场景",
        "transcription.vad_model_help": (
            "仅 Qwen-Audio 3.1 Streaming 生效。近场适合耳机/清晰人声，远场适合会议和混合音频。"
        ),
        "vad_model.default": "服务默认",
        "vad_model.far_field_meeting_16k": "远场 / 会议（16k）",
        "vad_model.near_meeting_16k": "近场 / 人声（16k）",
        "transcription.vocabulary_id": "热词表 ID",
        "transcription.vocabulary_id_help": (
            "可选。填写阿里云百炼预编译热词 vocabulary_id 以提升专有名词准确率。"
        ),
        "transcription.maximum_silence": "最长静音（毫秒）",
        "transcription.maximum_silence_help": (
            "填写 0 使用服务默认值；VAD 模式可填写 200–6000。"
        ),
        "transcription.multi_threshold": "多阈值 VAD",
        "transcription.multi_threshold_help": (
            "帮助 VAD 模式避免生成过长的句子。"
        ),
        "translation.title": "翻译",
        "translation.introduction": "选择字幕翻译服务与目标语言。",
        "translation.enable": "启用翻译",
        "translation.enable_help": "显示翻译后的字幕。",
        "translation.service": "服务与模型",
        "translation.provider": "服务商",
        "translation.model_preset.deepseek-flash": (
            "DeepSeek Flash（V4.1-Flash，推荐）"
        ),
        "translation.model_preset.deepseek-v4-pro": "DeepSeek V4 Pro（高质量）",
        "translation.model_preset.gemini-helium": (
            "Gemini Helium（Gemini 4 快速高质量）"
        ),
        "translation.model_preset.custom": "自定义模型…",
        "translation.model_preset_help.deepseek-flash": (
            "deepseek-flash · DeepSeek-V4.1-Flash，低延迟高性价比，默认关闭思考。"
        ),
        "translation.model_preset_help.deepseek-v4-pro": (
            "deepseek-v4-pro · DeepSeek-V4-Pro，更强语境理解与译文质量。"
        ),
        "translation.model_preset_help.gemini-helium": (
            "gemini-helium · Gemini 4 快速高质量模型，使用 minimal 思考降低延迟。"
        ),
        "translation.model_preset_help.custom": (
            "输入该服务商支持的任意模型 ID。"
        ),
        "translation.model_preset_help.custom_provider": (
            "输入目标接口支持的模型 ID。"
        ),
        "translation.custom_model_placeholder": "输入模型 ID",
        "translation.target_language": "目标语言",
        "translation.target_language_help": "翻译字幕使用的输出语言。",
        "translation.api_key_help": "仅保存在本机。",
        "translation.proxy_help": "留空时直连。",
        "translation.proxy_tooltip": (
            "用于翻译请求的可选 HTTP 代理，例如 http://127.0.0.1:7890。"
        ),
        "translation.base_url": "基础地址",
        "translation.base_url_help": "兼容 OpenAI 接口的 API 基础地址。",
        "translation.model": "模型",
        "translation.model_help": "当前服务商使用的模型标识。",
        "translation.thinking": "思考模式",
        "translation.thinking_help": (
            "可选择开启、关闭或默认；“默认”不会发送 thinking 参数。"
        ),
        "translation.temperature": "温度",
        "translation.temperature_help": "采样温度，取值范围为 0 到 2。",
        "translation.custom_prompt": "术语表 / 领域说明",
        "translation.custom_prompt_help": (
            "可选。注入到翻译系统提示词中，帮助统一专业术语或保留英文缩写。"
        ),
        "translation.custom_prompt_placeholder": (
            "例如：AI 学术讲座；KV Cache、RLHF、LoRA 保留英文"
        ),
        "display.window": "窗口与布局",
        "display.always_on_top": "始终置顶",
        "display.background_opacity": "背景不透明度",
        "display.mode": "字幕显示模式",
        "display.mode_help": "可选择双语对照、仅看译文或仅看原文。",
        "display.show_timestamps": "显示时间戳",
        "display.typography": "字体",
        "display.original_font": "原文大小",
        "display.translated_font": "译文大小",
        "display.preview": "实时样式预览",
        "display.preview_original": (
            "Mac Live Subtitle captures system audio cleanly."
        ),
        "display.preview_translated": (
            "Mac Live Subtitle 实时捕获系统音频并生成双语字幕。"
        ),
        "display.interface": "界面",
        "display.settings_language": "界面语言",
        "display.settings_language_help": "立即同步更新设置、菜单栏与字幕窗口。",
        "display_mode.bilingual": "双语对照（原文 + 译文）",
        "display_mode.translated": "仅显示译文",
        "display_mode.original": "仅显示原文",
        "provider.deepseek": "DeepSeek",
        "provider.gemini": "Gemini",
        "provider.custom": "自定义",
        "thinking.false": "关闭",
        "thinking.true": "开启",
        "thinking.auto": "默认",
        "validation.funasr_model": "请填写语音识别模型",
        "validation.funasr_proxy": (
            "语音识别代理必须是 HTTP 地址，例如 http://127.0.0.1:7890"
        ),
        "validation.workspace_id": "工作空间 ID 只能包含字母、数字和连字符",
        "validation.maximum_silence": (
            "最长静音必须为整数：0 或介于 200 到 6000 毫秒"
        ),
        "validation.translation_base_url": "自定义服务商必须填写基础地址",
        "validation.translation_model": "请填写翻译模型",
        "validation.translation_proxy": (
            "翻译代理必须是 HTTP 地址，例如 http://127.0.0.1:7890"
        ),
        "validation.target_language": "请填写目标语言",
        "validation.temperature": "温度必须是 0 到 2 之间的数字",
        "validation.extra_body": "翻译附加参数必须是 JSON 对象",
        "menu.subtitle_window": "字幕窗口",
        "menu.unlock_panel": "解锁字幕窗口",
        "menu.settings": "设置…",
        "menu.quit": "退出",
        "panel.placeholder": "点击播放按钮开始实时字幕",
        "panel.placeholder_listening": "等待语音…",
        "panel.placeholder_paused": "已暂停",
        "panel.state.connecting": "连接中…",
        "panel.state.paused": "已暂停",
        "panel.locked_header": "已锁定 · 从菜单栏解锁",
        "panel.action.start": "开始",
        "panel.action.pause": "暂停",
        "panel.action.resume": "继续",
        "panel.action.stop": "停止",
        "panel.action.pin_on": "窗口保持置顶",
        "panel.action.pin_off": "允许窗口被其他应用遮挡",
        "panel.action.settings": "设置",
        "panel.action.display_mode": "字幕显示模式",
        "panel.action.display_mode_disabled": "在设置中启用翻译后可切换显示模式",
        "panel.action.export": "导出或清空字幕",
        "panel.action.lock": "开启鼠标穿透（可从菜单栏解锁）",
        "panel.action.unlock": "解除字幕窗口锁定",
        "panel.action.jump_latest": "回到最新",
        "panel.action.open_privacy": "打开系统设置",
        "panel.export.copy_all": "复制全部字幕",
        "panel.export.srt": "导出为 SRT…",
        "panel.export.markdown": "导出为 Markdown…",
        "panel.export.clear": "清空当前字幕",
        "panel.export.copied": "已复制到剪贴板",
        "panel.export.saved": "已保存到",
        "panel.export.empty": "当前没有可导出的字幕",
        "status.starting": "正在启动…",
        "status.connecting": "正在连接…",
        "status.connected": "已连接",
        "status.paused": "已暂停",
        "status.reconnecting": "连接断开，正在重连（{attempt}/{total}）…",
        "error.init_prefix": "初始化失败：",
        "error.pipeline_prefix": "运行错误：",
        "error.stopped_prefix": "已停止：",
        "error.stop_timeout": "停止超时（{seconds} 秒）",
    },
}


def settings_text(language: str, key: str) -> str:
    table = SETTINGS_STRINGS.get(language) or SETTINGS_STRINGS["en"]
    return table[key]
