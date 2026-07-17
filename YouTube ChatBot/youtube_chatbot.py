from backend.youtube_chatbot import YouTubeChatbot


def main() -> None:
    video_id = input("YouTube video ID: ").strip()
    bot = YouTubeChatbot()
    bot.get_status(video_id)

    print("English captions loaded. Ask questions about the video. Press Ctrl+C to exit.")
    while True:
        question = input("\nQuestion: ").strip()
        if not question:
            continue
        response = bot.answer(video_id, question)
        print("\nAnswer:")
        print(response["answer"])
        if response["sources"]:
            print("\nSources:")
            for source in response["sources"]:
                print(f"- {source['label']}: {source['text']}")


if __name__ == "__main__":
    main()
