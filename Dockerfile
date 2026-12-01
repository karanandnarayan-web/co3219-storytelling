FROM python:3.12-slim
WORKDIR /app
COPY app/agent.py .
USER 1000
EXPOSE 8080
CMD ["python", "agent.py"]
