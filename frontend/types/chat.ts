export type Message = {
  text: string;

  isUser: boolean;

  citationPage?: number;

  citationText?: string;

  spoken?: boolean;
};

export type Chat = {
  id: string;

  title: string;
  messages: Message[];
  hasMore?: boolean;
};