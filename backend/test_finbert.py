import os
from dotenv import load_dotenv
from transformers import pipeline

load_dotenv()

finbert = pipeline(
    "sentiment-analysis",
    model="ProsusAI/finbert",
    token=os.getenv("HF_TOKEN") or None,
    device=-1
)

news = [
    "The company reported strong profit growth.",
    "The company suffered heavy financial losses.",
    "The company announced its annual meeting."
]

for text in news:
    result = finbert(text)
    print("News:", text)
    print("Sentiment:", result)
    print("-" * 50)
