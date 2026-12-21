# 爆分王｜TG 電子機率研究（私人測試版）

原創 Telegram 私人機率教學機器人。三種虛構教學模型的理論 RTP 都為 96%，單局返還分布不同。不是市售遊戲實際 RTP、也沒有即時遊戲或房間數據。所有模擬均使用虛擬點數，不可預測真實遊戲下一局。沒有付費資料 API、真錢投注、會員收費、導流或下注推薦功能。

## 先預覽（不需 Telegram Token）
安裝 Python 3.10 以上，解壓後在資料夾開啟終端機，執行：
```
python bot.py --demo
python -m unittest -v
```

## 建立新 Telegram Bot
1. 在 Telegram 找官方 @BotFather，輸入 /newbot。
2. 顯示名稱例如「爆分王｜電子機率研究」；username 自行選一個尚未被使用且以 bot 結尾的名稱。
3. Token 私下保管，不要貼到聊天、程式碼或 GitHub。
4. 若不知道自己的 Telegram 數字 ID，先在本機執行 `python bot.py --whoami`，輸入新 bot 的 token（隱藏輸入），用自己的 Telegram 對新 bot 傳 /start，再按 Enter。只把自己的數字 ID 用於後續設定。這個工具僅適用尚未設定 webhook 的新 bot。

## GitHub + Render 免費測試部署
1. 建立一個新的 GitHub 私人 repository，例如 electronic-research-tg；不要覆蓋原本百家樂 repository。
2. 將解壓後的 bot.py、test_bot.py、README.md、.gitignore 上傳至同一個目錄。
3. Render New → Web Service，選取新 repo 和 main 分支。
4. Python 3；若檔案在根目錄，Root Directory 留空；若上傳的是整個 electronic-tg 資料夾，就填 electronic-tg。
5. Build Command：`python -m unittest -v`
6. Start Command：`python bot.py`
7. 選 Free ($0/month)，未確認免費額度前不要開通付費方案。
8. Environment Variables:
   - BOT_TOKEN：新 bot 的 token。
   - TG_WEBHOOK_SECRET：至少 24 字元的隨機英數與 - 或 _，用 Generate 或本機指令 `python -c "import secrets; print(secrets.token_urlsafe(32))"` 產生。
   - TG_ALLOWED_IDS：自己的 Telegram 數字 ID，多人私人測試用逗號分隔、不含空格。
   - RENDER_EXTERNAL_URL：Render 通常自動提供此變數；若沒有，填該服務 HTTPS 公開網址。
9. Health Check Path：/healthz，程式啟動時自動註冊 /telegram webhook。
10. 部署顯示 Live 後，在新 bot 傳 /start，逐一測試樣本選擇、模擬、統計、清除。

Render 免費服務會休眠，喚醒有延遲；SQLite 及去重紀錄都在暫存檔，重啟、休眠和重新部署後可能遺失。這個版本不是正式商用會員系統，也沒有持久化後台。使用者只允許在私人聊天室中操作，白名單外不會回覆。請勿使用已部署的舊百家樂 token，否則會改寫舊 bot webhook。

## 官方文件
- https://core.telegram.org/bots/api
- https://render.com/docs/free
