
import os
import json
import requests
from fastapi import FastAPI, Request, HTTPException
from groq import Groq

# 1. إعداد التطبيق
app = FastAPI()

# 2. جلب المفاتيح السرية من بيئة النظام (Environment Variables)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
SHEET_URL = os.getenv("SHEET_URL")

# التحقق من وجود المفاتيح قبل بدء التشغيل
if not GROQ_API_KEY or not SHEET_URL:
    raise RuntimeError("برجاء التأكد من ضبط GROQ_API_KEY و SHEET_URL في إعدادات البيئة.")

# 3. تهيئة عميل Groq
client = Groq(api_key=GROQ_API_KEY)

@app.get("/")
def health_check():
    """اختصار للتأكد أن السيرفر يعمل"""
    return {"status": "Online", "message": "Real Estate AI System is Running"}

@app.post("/webhook")
async def handle_lead(request: Request):
    try:
        # أ- استقبال البيانات من ManyChat
        incoming_data = await request.json()
        
        message_content = incoming_data.get("message", "")
        customer_name = incoming_data.get("name", "Unknown")
        customer_phone = incoming_data.get("phone", "No Phone")

        if not message_content:
            return {"status": "ignored", "reason": "No message content"}

        # ب- إرسال البيانات للـ AI للتحليل
        system_instructions = (
            "أنت خبير تصنيف عملاء عقارات في مصر. "
            "حلل الرسالة واستخرج JSON فقط يحتوي على: "
            "budget, area, purpose, status (Hot/Warm/Cold)."
        )

        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_instructions},
                {"role": "user", "content": message_content}
            ],
            model="llama3-8b-8192",
            response_format={"type": "json_object"}
        )

        # ج- تجهيز البيانات النهائية
        analysis_result = json.loads(chat_completion.choices[0].message.content)
        analysis_result.update({
            "name": customer_name,
            "phone": customer_phone,
            "original_message": message_content
        })

        # د- إرسال البيانات إلى Google Sheets
        sheet_response = requests.post(SHEET_URL, json=analysis_result)
        
        if sheet_response.status_code == 200:
            return {"status": "success", "data_saved": True}
        else:
            return {"status": "partial_success", "error": "Sheet update failed"}

    except Exception as e:
        # تسجيل الخطأ لغرض التتبع (Logging)
        print(f"Error occurred: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")