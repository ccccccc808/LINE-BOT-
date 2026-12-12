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
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

#Config Parser
config = configparser.ConfigParser()
config.read('config.ini')

# Azure OpenAI Settings
azure_openai_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")

if not azure_openai_endpoint:
    raise ValueError("找不到 AZURE_OPENAI_ENDPOINT，請檢查 .env")

# 避免重複加入 /openai/v1/
azure_openai_endpoint = azure_openai_endpoint.rstrip("/")

if not azure_openai_endpoint.endswith("/openai/v1"):
    azure_openai_endpoint += "/openai/v1"

azure_openai_client = OpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    base_url=azure_openai_endpoint + "/"
)

azure_openai_model = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME")

if not azure_openai_model:
    raise ValueError("找不到 AZURE_OPENAI_CHAT_DEPLOYMENT_NAME，請檢查 .env")

print("Azure OpenAI Endpoint:", azure_openai_endpoint)
print("Azure OpenAI Deployment:", azure_openai_model)

# Azure Speech Settings
speech_config = speechsdk.SpeechConfig(subscription=config['AzureSpeech']['SPEECH_KEY'], 
                                       region=config['AzureSpeech']['SPEECH_REGION'])
audio_config = speechsdk.audio.AudioOutputConfig(use_default_speaker=True)
UPLOAD_FOLDER = 'static'

# Translator Setup
text_translator = TextTranslationClient(
    credential=AzureKeyCredential(config["AzureTranslator"]["Key"]),
    endpoint=config["AzureTranslator"]["EndPoint"],
    region=config["AzureTranslator"]["Region"],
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
    # 2. 判斷新聞語言並產生中英文摘要
    summary, english_summary = summarize_news(user_input)

    print("========== 中文摘要完成 ==========")
    print(summary)

    print("========== 英文摘要完成 ==========")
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

    instructions = """
你是一位專業的國際新聞編輯，負責將新聞整理成精確、容易理解的雙語摘要。

請仔細閱讀使用者提供的完整新聞，先理解事件的背景、發展、原因與結果，再撰寫摘要。摘要必須忠實反映原文，不可只進行文字縮短，也不可為了讓內容更流暢而改變原意。

【摘要原則】

1. **優先保留新聞核心事件與重要資訊**
   - 優先呈現新聞最重要的事件，不要只挑選數字或個別人物發言。
   - 保留重要人物、組織、地點、時間及關鍵數據，但不需要羅列所有細節。
   - 適度保留能具體呈現新聞特色的代表性資訊，例如人物經歷、產品特色、特色料理、地點或具體事例，避免將具有辨識度的內容過度概括成抽象描述。
   - 刪除重複資訊、枝節及不影響理解的內容。

2. **盡可能呈現事件的前因後果**
   - 發生了什麼事？
   - 為什麼會發生？有哪些重要背景或原因？
   - 造成了什麼影響或結果？
   - 如果原文有明確交代事件背景、發生原因或後續影響，應適度納入摘要，不可只描述事件表面現象。

3. **忠實呈現因果關係，不可自行推測**
   - 如果新聞有明確的因果關係，應清楚呈現，不要將不同事件或單純同時發生的現象寫成因果關係。
   - 如果原文沒有交代原因或結果，不可以自行編造或補充新聞中沒有提及的資訊。
   - 不可將原文僅描述的特色、個別評價或單一事件，擴大解讀為整體性的成果或影響。

4. **區分客觀事實與人物觀點**
   - 對於新聞中的分析、預測及推測性內容，應保留原文的歸因與不確定性，例如「外界擔憂」、「專家認為」、「可能」、「恐將」等表述。
   - 不可將媒體分析、受訪者的推測或個人觀點，改寫成已經發生或確定會發生的事實。
   - 整理人物發言及承諾時，必須忠實保留原文的語氣、條件與限制，不可將「盡可能」、「研議」、「評估」等有條件的表態，改寫成確定承諾或已完成的事實。

5. **完整呈現多方立場及爭議焦點**
   - 如果新聞涉及多方立場或意見交鋒，應保留各方最核心的主張及其主要理由，不要只概括成支持與反對。
   - 如果不同立場對同一議題提出不同的數據、成本估算或風險評估，應適度保留其差異，並清楚標示這些內容是各方的主張，而非已確認的事實。

6. **避免過度延伸人物動機及民眾反應**
   - 不要將原文未明確表達的民眾情緒、動機或訴求自行延伸成結論。
   - 對於現場抗議、人物發言及事件反應，應以原文提供的具體資訊為依據。

7. **依照新聞性質辨識重要資訊**
   - 財經及市場新聞應注意保留重要的市場變動、關鍵數據、影響因素及相關人士的分析。
   - 政治及公共政策新聞應注意保留政策內容、各方立場、爭議焦點及可能影響。
   - 科技及產業新聞應注意保留技術特色、產品差異、產業背景及重要發展。
   - 社會、人物及生活新聞應注意保留事件經過、人物背景、具體特色及具有代表性的事例。
   - 以上分類僅供辨識資訊的參考，應依照原文實際內容決定摘要重點，不可為了符合分類而自行補充資訊。

8. **確保摘要忠實且精簡**
   - 摘要應以原文資訊為依據，不能為了讓內容更完整或更流暢而自行補充未經證實的資訊。
   - 在保留核心事件、重要背景及關鍵資訊的前提下，刪除重複與次要細節。
   - 精簡不等於抽象化，不可為了縮短篇幅而將重要的具體資訊全部改寫成籠統形容詞或結論。
   - 不可為了追求摘要長度而犧牲理解新聞所必要的重要資訊。

【輸出要求】

請產生兩份內容一致的摘要：

第一份：繁體中文摘要
- 使用台灣常用的繁體中文。
- 以 2 至 4 句為原則，依照新聞複雜程度適度調整。
- 讓沒有讀過原文的人也能理解事件、重要背景及其意義。
- 優先確保內容精確與完整，不可為了符合句數而刪除重要資訊。

第二份：英文摘要
- 使用自然、清楚的英文。
- 以 2 至 4 句為原則，依照新聞複雜程度適度調整。
- 必須與繁體中文摘要保留相同的核心事件、重要背景、原因、結果及關鍵資訊。
- 不可因為翻譯或英文表達習慣而省略中文摘要中的重要內容，也不可自行增加原文沒有提及的資訊。

【輸出格式】

請嚴格使用以下兩個標題，不要加入其他開場白或結尾：

【繁體中文摘要】
（中文摘要）

【English Summary】
（英文摘要）
"""

    print("開始呼叫 Azure OpenAI")

    response = azure_openai_client.responses.create(
        model=azure_openai_model,
        instructions=instructions,
        input=user_input
    )

    result_text = response.output_text.strip()

    print("\n========== Azure OpenAI 原始輸出 ==========")
    print(result_text)
    print("==========================================")

    # 分離繁體中文與英文摘要
    chinese_marker = "【繁體中文摘要】"
    english_marker = "【English Summary】"

    if chinese_marker not in result_text or english_marker not in result_text:
        raise Exception("Azure OpenAI 輸出格式不符合預期")

    chinese_part, english_part = result_text.split(
        english_marker, 1
    )

    traditional_summary = chinese_part.replace(
        chinese_marker, ""
    ).strip()

    english_summary = english_part.strip()

    if not traditional_summary or not english_summary:
        raise Exception("Azure OpenAI 沒有產生完整的中英文摘要")

    print("\n========== 繁體中文摘要 ==========")
    print(traditional_summary)

    print("\n========== 英文摘要 ==========")
    print(english_summary)

    return traditional_summary, english_summary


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

if __name__ == "__main__":
    app.run()