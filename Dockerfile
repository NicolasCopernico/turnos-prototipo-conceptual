# INV-10: imagen reproducible; sin secretos ni puertos fijos (todo llega por variables de entorno).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencias primero: esta capa se reutiliza mientras requirements.txt no cambie.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Precarga la base vectorial ./chroma_db con las políticas del consultorio (y descarga el modelo de embeddings, D-17).
RUN python ingestar_conocimiento.py

EXPOSE 8000

# Forma shell para expandir ${PORT}: plataformas cloud (Render/Railway) lo asignan dinámicamente.
CMD sh -c "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"
