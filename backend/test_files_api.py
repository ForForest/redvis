import google.genai as genai
import os
from dotenv import load_dotenv

load_dotenv("../.env")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
files = list(client.files.list())
print("Files API 可用，当前文件数:", len(files))
