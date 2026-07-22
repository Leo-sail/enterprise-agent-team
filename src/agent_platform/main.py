import uvicorn


def run() -> None:
    uvicorn.run(
        "agent_platform.api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    run()
