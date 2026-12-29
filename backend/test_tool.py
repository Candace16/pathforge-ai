import base64
import sys
from google.genai import types

p = types.Part.from_function_response(name="get_weather", response={"result": "sunny"})
p.function_response.id = "call_123"
print("SUCCESS:", p.function_response.id)

