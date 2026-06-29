export const streamAIResponse =
  async (
    sessionId: number | string,
    question: string,
    documentIds: number[],
    onChunk: (
      chunk: string
    ) => void
  ) => {
    const token = localStorage.getItem("token");
    const response =
      await fetch(
        `/api/chat/sessions/${sessionId}/stream`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
          },
          body: JSON.stringify({
            question,
            document_ids: documentIds
          }),
        }
      );

    if (!response.body)
      return;

    const reader =
      response.body.getReader();

    const decoder =
      new TextDecoder();

    while (true) {
      const {
        done,
        value,
      } = await reader.read();

      if (done) break;

      const chunk =
        decoder.decode(value);

      onChunk(chunk);
    }
  };