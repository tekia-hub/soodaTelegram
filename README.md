# سودا تلگرام — SoodaTelegram

پست خودکار روزانهٔ کانال تلگرام سودا (@soodabourse): گزارش پیش‌بازار و جمع‌بندی بازار بورس تهران، با تصویر شیشه‌ای (Glassmorphism) و دادهٔ زنده.

## ساختار
```
telegram/
  sooda_post.py      ← گرفتن داده + ساخت تصویر + ارسال
  post-template.html ← قالب شیشه‌ای ۱۲۸۰×۷۲۰ (فونت وزیرمتن و نقشهٔ انکسار داخلش تعبیه شده)
.github/workflows/
  sooda-telegram.yml ← زمان‌بندی: شنبه تا چهارشنبه ۸:۴۰ و ۱۳:۱۵ تهران
  keepalive.yml      ← جلوگیری از خاموشی زمان‌بندی (قانون ۶۰ روز GitHub)
```

## Secrets لازم (Settings → Secrets → Actions)
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT` (= @soodabourse)

## اجرای دستی
Actions → «Sooda Telegram Posts» → Run workflow → انتخاب morning یا closing.

## منبع داده
tgju.org (شاخص کل بورس، دلار، انس طلا، نفت برنت). tsetmc.com از سرورهای خارجی در دسترس نیست؛ ریز نمادها در نسخه‌های بعدی اضافه می‌شود.

## سلب مسئولیت
گزارش‌ها صرفاً اطلاع‌رسانی‌اند و توصیهٔ خرید/فروش نیستند.
