# LINE Bot－中英文新聞摘要系統

## 一、專案介紹

本專案使用 Python 開發 LINE Bot 新聞摘要系統，整合 Azure OpenAI、Azure Speech Services 及 LINE Messaging API，讓使用者能透過 LINE 傳送新聞內容，快速取得繁體中文與英文摘要，並將摘要轉換成語音檔。

本系統希望降低閱讀長篇新聞所需的時間，讓使用者能以文字及語音兩種方式掌握新聞重點，同時透過中英文摘要協助使用者接觸不同語言的新聞資訊。

## 二、功能特色

- **中英文新聞摘要：** 使用 Azure OpenAI 分析使用者提供的新聞，產生繁體中文及英文摘要。
- **重點資訊整理：** 著重保留新聞核心事件、背景資訊、因果關係、重要數據及多方立場，提升摘要的準確性與完整性。
- **中文語音生成：** 使用 Azure Speech Services 將繁體中文摘要轉換為 MP3 音檔。
- **英文語音生成：** 將英文摘要轉換為 MP3 音檔，提供英文聽力練習的機會。
- **LINE Bot 自動回覆：** 使用者傳送新聞後，系統會自動回傳中文文字摘要，以及中英文兩種語音檔。

## 三、使用技術

| 技術 | 用途 |
|---|---|
| Python | 主要程式語言 |
| Flask | 建立 Web 應用程式及接收 LINE Webhook |
| LINE Messaging API | 接收使用者訊息及回傳摘要 |
| Azure OpenAI | 分析新聞並生成中英文摘要 |
| Azure Speech Services | 將文字摘要轉換為語音 |
| Azure Translator | 提供文字翻譯及語言轉換功能 |
| librosa | 計算語音檔長度 |

## 四、專案架構

```text
LINE-BOT/
│
├── app.py                 # 主要程式
├── config.ini             # LINE 與 Azure 服務設定
├── .env                   # Azure OpenAI 環境變數
├── requirements.txt       # Python 套件需求
├── .gitignore             # Git 忽略檔案設定
│
└── static/
    ├── chinese_audio.mp3  # 中文摘要語音檔
    └── english_audio.mp3  # 英文摘要語音檔
```

## 五、系統執行流程

1. 使用者透過 LINE Bot 傳送新聞內容。
2. Flask 接收 LINE Webhook 傳來的訊息。
3. Azure OpenAI 分析新聞內容，產生繁體中文及英文摘要。
4. Azure Speech Services 分別將兩種語言的摘要轉換成 MP3 語音檔。
5. 系統計算語音檔長度，並透過 LINE Messaging API 回傳中文文字摘要及中英文語音檔。

## 六、安裝與執行方式

### 1. 複製專案

```bash
git clone https://github.com/ccccccc808/LINE-BOT-.git
cd LINE-BOT-
```

### 2. 建立虛擬環境

```bash
python -m venv .venv
```

啟動虛擬環境（Windows PowerShell）：

```bash
.venv\Scripts\Activate.ps1
```

### 3. 安裝所需套件

```bash
pip install -r requirements.txt
```

### 4. 設定環境變數

在專案根目錄建立 `.env`，填入自己的 Azure OpenAI 設定：

```env
AZURE_OPENAI_ENDPOINT=your_azure_openai_endpoint
AZURE_OPENAI_API_KEY=your_azure_openai_api_key
AZURE_OPENAI_CHAT_DEPLOYMENT_NAME=your_deployment_name
```

### 5. 設定 config.ini

在專案根目錄建立 `config.ini`，填入 LINE 與 Azure 服務的相關設定：

```ini
[Line]
CHANNEL_ACCESS_TOKEN=your_line_channel_access_token
CHANNEL_SECRET=your_line_channel_secret

[AzureSpeech]
SPEECH_KEY=your_azure_speech_key
SPEECH_REGION=your_azure_speech_region

[AzureTranslator]
Key=your_azure_translator_key
Region=your_azure_translator_region
EndPoint=your_azure_translator_endpoint

[Deploy]
URL=your_public_webhook_url
```

### 6. 啟動程式

```bash
python app.py
```

啟動 Flask 後，需設定公開的 Webhook URL，並在 LINE Developers Console 完成 Webhook 連線設定，才能讓 LINE Bot 正常接收使用者訊息。

## 七、資料安全注意事項

- `.env` 及 `config.ini` 包含 API 金鑰、LINE Token 等機密資訊，不應上傳至公開 GitHub Repository。
- 請確認 `.gitignore` 已排除上述設定檔。
- 使用者需自行申請並設定 LINE Messaging API 與 Azure 服務相關資源，才能執行本專案。

## 八、未來優化方向

- 持續提升不同類型新聞的摘要準確度與資訊完整性。
- 改善中英文摘要的語意一致性與表達自然度。
- 優化語音生成品質及使用者操作體驗。