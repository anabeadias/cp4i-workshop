FROM python:3.11-slim

# evita arquivos .pyc e melhora logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# diretório da app
WORKDIR /app

# copia dependências primeiro (melhor cache)
COPY requirements.txt .

# instala dependências
RUN pip install --no-cache-dir -r requirements.txt

# copia o resto da aplicação
COPY . .

# expõe porta da API
EXPOSE 8000

# comando para rodar a API
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]