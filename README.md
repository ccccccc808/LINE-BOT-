# LINE 新聞摘要與語音翻譯系統

## 專案簡介
本專案結合 LINE Messaging API 與 Microsoft Azure AI 服務，使用者只需透過 LINE 傳送新聞文章，即可自動取得精簡的繁體中文摘要，以及中、英文語音播放，讓使用者能更快速地掌握新聞重點。

## 主要功能
- **新聞摘要：** 使用 Azure AI Language 將新聞內容濃縮為精簡摘要。
- **英文翻譯：** 使用 Azure Translator 將中文摘要翻譯成英文。
- **中文語音：** 使用 Azure Speech 將中文摘要轉換為語音。
- **英文語音：** 將英文摘要轉換為語音。
- **LINE 整合：** 透過 LINE Bot 回傳摘要文字及中英文音檔。

## 使用技術
- Python
- Flask
- LINE Messaging API
- Azure AI Language
- Azure Translator
- Azure Speech
- ngrok

## 執行方式
1. 安裝所需套件：
   ```bash
   pip install -r requirements.txt
   ```
2. 於 `config.ini` 設定 LINE 與 Azure 服務所需的 API Key、Endpoint 等資訊。
3. 啟動 Flask：
   ```bash
   python app.py
   ```
4. 使用 ngrok 建立公開連線，並將網址設定至 LINE Webhook。
5. 透過 LINE Bot 傳送新聞文章，即可接收摘要及語音檔。

## 專案目標
整合文字摘要、語言翻譯與語音合成技術，打造便利的多語言新聞閱讀與聆聽工具。
