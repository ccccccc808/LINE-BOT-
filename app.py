import sys
import configparser

# Azure Speech
import os
import azure.cognitiveservices.speech as speechsdk
import librosa

# Azure Translation
from azure.ai.translation.text import TextTranslationClient
# from azure.ai.translation.text.models import InputTextItem
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import HttpResponseError

from flask import Flask, request, abort
from linebot.v3 import (
    WebhookHandler
)
from linebot.v3.exceptions import (
    InvalidSignatureError
)
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent,
)
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
    AudioMessage
)
from azure.ai.textanalytics import (
    TextAnalyticsClient,
    AbstractiveSummaryAction
)

#Config Parser
config = configparser.ConfigParser()
config.read('config.ini')

# Azure Speech Settings
speech_config = speechsdk.SpeechConfig(subscription=config['AzureSpeech']['SPEECH_KEY'], 
                                       region=config['AzureSpeech']['SPEECH_REGION'])
audio_config = speechsdk.audio.AudioOutputConfig(use_default_speaker=True)
UPLOAD_FOLDER = 'static'

# Azure Language Settings
language_endpoint = config["AzureLanguage"]["AZURE_LANGUAGE_ENDPOINT"]
language_key = config["AzureLanguage"]["AZURE_LANGUAGE_KEY"]

text_analytics_client = TextAnalyticsClient(
    endpoint=language_endpoint,
    credential=AzureKeyCredential(language_key)
)

# Translator Setup
text_translator = TextTranslationClient(
    credential=AzureKeyCredential(config["AzureTranslator"]["Key"]),
    endpoint=config["AzureTranslator"]["EndPoint"],
    region=config["AzureTranslator"]["Region"],
)
text_analytics_client = TextAnalyticsClient(
    endpoint=config["AzureLanguage"]["AZURE_LANGUAGE_ENDPOINT"],
    credential=AzureKeyCredential(config["AzureLanguage"]["AZURE_LANGUAGE_KEY"])
)

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

channel_access_token = config['Line']['CHANNEL_ACCESS_TOKEN']
channel_secret = config['Line']['CHANNEL_SECRET']
if channel_secret is None:
    print('Specify LINE_CHANNEL_SECRET as environment variable.')
    sys.exit(1)
if channel_access_token is None:
    print('Specify LINE_CHANNEL_ACCESS_TOKEN as environment variable.')
    sys.exit(1)

handler = WebhookHandler(channel_secret)

configuration = Configuration(
    access_token=channel_access_token
)

@app.route("/callback", methods=['POST'])
def callback():
    # get X-Line-Signature header value
    signature = request.headers['X-Line-Signature']
    # get request body as text
    body = request.get_data(as_text=True)
    app.logger.info("Request body: " + body)

    # parse webhook body
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'


@handler.add(MessageEvent, message=TextMessageContent)
def message_text(event):
    print("========== 新版 message_text 已啟動 ==========")
    # 1. 取得使用者傳來的新聞
    user_input = event.message.text
    print("收到 LINE 新聞，字數：", len(user_input))
    # 2. 產生中文摘要
    summary = summarize_news(user_input)

    print("========== 中文摘要完成 ==========")
    print(summary)

    # 3. 將中文摘要翻譯成英文
    english_summary, detected_language = azure_translate(summary)

    print("========== 英文翻譯完成 ==========")
    print(english_summary)

    # 4. 產生中文音檔
    chinese_audio_duration = azure_speech(
        summary,
        "zh-Hant",
        "chinese_audio.mp3"
    )
    print("========== 中文音檔完成 ==========")

    # 5. 產生英文音檔
    english_audio_duration = azure_speech(
        english_summary,
        "en",
        "english_audio.mp3"
    )
    print("========== 英文音檔完成 ==========")

    # 6. 建立音檔網址
    chinese_audio_url = (
        config["Deploy"]["URL"] + "/static/chinese_audio.mp3"
    )

    english_audio_url = (
        config["Deploy"]["URL"] + "/static/english_audio.mp3"
    )

    # 7. 回覆 LINE
    with ApiClient(configuration) as api_client:

        line_bot_api = MessagingApi(api_client)

        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[
                    TextMessage(text=summary),

                    AudioMessage(
                        originalContentUrl=chinese_audio_url,
                        duration=chinese_audio_duration
                    ),

                    AudioMessage(
                        originalContentUrl=english_audio_url,
                        duration=english_audio_duration
                    )
                ]
            )
        )

def azure_translate_to_simplified(user_input):

    response = text_translator.translate(
        body=[user_input],
        to_language=["zh-Hans"]
    )

    translation = response[0]
    return translation.translations[0].text, translation.detected_language.language


def azure_translate_to_traditional(user_input):

    response = text_translator.translate(
        body=[user_input],
        to_language=["zh-Hant"]
    )

    translation = response[0]
    return translation.translations[0].text, translation.detected_language.language

# Azure Translator: Chinese Script Conversion
def azure_translate_chinese(user_input, target_language):

    response = text_translator.translate(
        body=[user_input],
        to_language=[target_language]
    )

    translation = response[0]

    return translation.translations[0].text

# Azure News Summarization


def summarize_news(user_input):
    print("進入 summarize_news()")

    # Step 1. Convert Traditional Chinese to Simplified Chinese
    simplified_text = azure_translate_chinese(
        user_input,
        "zh-Hans"
    )

    # Step 2. Prepare the document
    documents = [simplified_text]

    # Step 3. Start abstractive summarization
    poller = text_analytics_client.begin_analyze_actions(
        documents,
        language="zh-hans",
        display_name="News Summarization",
        actions=[
            AbstractiveSummaryAction(sentence_count=2)
        ],
    )

    # Step 4. Get summarization results
    document_results = poller.result()

    summary = ""

    # Step 5. Extract summary
    for doc, action_results in zip(documents, document_results):
        for result in action_results:

            print("Result kind:", result.kind)
            print("Is error:", result.is_error)

            if result.kind == "AbstractiveSummarization":
                for item in result.summaries:
                    summary += item.text + "\n"

            if result.is_error:
                print("Error code:", result.error.code)
                print("Error message:", result.error.message)

    print("Azure 原始摘要：")
    print(summary)

    if not summary.strip():
        raise Exception("Azure 沒有產生任何摘要")


    # Step 6. Summarize again to make it shorter
    print("開始第二階段摘要")

    short_documents = [summary]

    short_poller = text_analytics_client.begin_analyze_actions(
        short_documents,
        language="zh-hans",
        display_name="Short News Summarization",
        actions=[
        AbstractiveSummaryAction(sentence_count=1)
        ],
    )

    short_results = short_poller.result()

    short_summary = ""

    for doc, action_results in zip(short_documents, short_results):
        for result in action_results:

            if result.kind == "AbstractiveSummarization":
                for item in result.summaries:
                    short_summary += item.text + "\n"

            if result.is_error:
                print("第二階段摘要錯誤：", result.error.message)

    if not short_summary.strip():
        raise Exception("第二階段摘要沒有產生結果")

    print("第二階段摘要結果：")
    print(short_summary)

    # Step 7. Convert summary back to Traditional Chinese
    traditional_summary = azure_translate_chinese(
        short_summary,
        "zh-Hant"
    )

    print("最終中文摘要：")
    print(traditional_summary)

    return traditional_summary


def azure_translate(user_input):

    try:
        target_languages = ["en"]
        # input_text_elements = [InputTextItem(text=user_input)]
        input_text_elements = [user_input]

        response = text_translator.translate(
            body=input_text_elements, to_language=target_languages
        )
        print(response)
        translation = response[0] if response else None

        if translation:
            return translation.translations[0].text, translation.detected_language.language

    except HttpResponseError as exception:
        print(f"Error Code: {exception.error}")
        print(f"Message: {exception.error.message}")


def azure_speech(user_input, detected_language, file_name):

    # 1. 設定音檔格式
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio16Khz64KBitRateMonoMp3
    )

    # 2. 根據語言選擇語音
    if detected_language == "en":
        speech_config.speech_synthesis_voice_name = "en-US-JennyNeural"

    elif detected_language == "zh-Hant" or detected_language == "zh-Hans":
        speech_config.speech_synthesis_voice_name = "zh-TW-HsiaoChenNeural"

    else:
        speech_config.speech_synthesis_voice_name = "en-US-JennyNeural"

    # 3. 設定輸出檔案路徑
    file_path = "static/" + file_name

    file_config = speechsdk.audio.AudioOutputConfig(
        filename=file_path
    )

    # 4. 建立語音合成器
    speech_synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=file_config
    )

    # 5. 將文字轉換成語音
    result = speech_synthesizer.speak_text_async(user_input).get()

    # 6. 檢查語音合成結果
    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:

        print("Speech synthesized successfully!")
        print("Audio saved to:", file_path)

        # 7. 計算音檔長度（毫秒）
        audio_duration = round(
            librosa.get_duration(path=file_path) * 1000
        )

        print("Audio duration:", audio_duration)

        return audio_duration

    elif result.reason == speechsdk.ResultReason.Canceled:

        cancellation_details = result.cancellation_details

        print(
            "Speech synthesis canceled:",
            cancellation_details.reason
        )

        if cancellation_details.reason == speechsdk.CancellationReason.Error:
            print("Error details:", cancellation_details.error_details)

        return None

# Test Azure Speech

test_chinese = "台灣經濟近期表現有所改善。"
test_english = "Taiwan's economy has shown improvement recently."

chinese_duration = azure_speech(
    test_chinese,
    "zh-Hant",
    "chinese_audio.mp3"
)

english_duration = azure_speech(
    test_english,
    "en",
    "english_audio.mp3"
)

print("中文音檔長度：", chinese_duration)
print("英文音檔長度：", english_duration)

if __name__ == "__main__":
    app.run()