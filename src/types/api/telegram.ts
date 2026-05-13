export interface TelegramBindingCodeResponse {
  code: string;
  expires_in: number;
  bot_username: string;
}

export interface TelegramBindingStatusResponse {
  status: string;
  telegram_id?: string;
  valid?: boolean;
}
