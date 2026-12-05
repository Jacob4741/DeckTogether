# DeckTogether
Hack K-State 2026 Project

Creating Anaconda Environment Steps

conda create -n decktogether python=3.12 -y

conda activate decktogether

pip install fastapi "uvicorn[standard]" psycopg2-binary

pip install google-genai elevenlabs python-dotenv

pip install httpx pytest
