import discord
import tweepy
import asyncio
import json
import logging
from datetime import datetime

# ================== CONFIG ==================
with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

DISCORD_TOKEN = config["discord_token"]
DISCORD_CHANNEL_ID = int(config["channel_id"])

TWITTER_BEARER_TOKEN = config["twitter_api"]["bearer_token"]

TWITTER_HANDLES = config["handles"]
CHECK_INTERVAL = config["check_interval_minutes"] * 60  # seconds

# ================== LOGGING ==================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# ================== TWITTER CLIENT ==================
twitter_client = tweepy.Client(bearer_token=TWITTER_BEARER_TOKEN, wait_on_rate_limit=False)

# Store last seen tweet IDs
last_seen_ids = {handle.lower(): None for handle in TWITTER_HANDLES}

# ================== DISCORD CLIENT ==================
intents = discord.Intents.default()
discord_client = discord.Client(intents=intents)


async def check_tweets():
    while True:
        for handle in TWITTER_HANDLES:
            logging.info(f"Checking tweets from @{handle}")

            try:
                user = twitter_client.get_user(username=handle)
                if not user.data:
                    logging.error(f"User not found: {handle}")
                    continue

                user_id = user.data.id
                tweets = twitter_client.get_users_tweets(
                    id=user_id,
                    since_id=last_seen_ids[handle.lower()],
                    max_results=5,
                    tweet_fields=["created_at"]
                )

                if tweets.data:
                    for tweet in reversed(tweets.data):  # send oldest first
                        tweet_id = tweet.id
                        last_seen_ids[handle.lower()] = max(
                            last_seen_ids[handle.lower()] or 0, tweet_id
                        )

                        channel = discord_client.get_channel(DISCORD_CHANNEL_ID)
                        tweet_url = f"https://twitter.com/{handle}/status/{tweet_id}"
                        msg = f"🐦 New tweet from @{handle}: {tweet_url}"
                        await channel.send(msg)
                        logging.info(f"Posted new tweet from @{handle}")

            except tweepy.TooManyRequests as e:
                reset_time = int(e.response.headers.get("x-rate-limit-reset", 60))
                wait_for = max(reset_time - int(datetime.now().timestamp()), 60)
                logging.warning(f"Rate limit hit for @{handle}, sleeping {wait_for} seconds...")
                await asyncio.sleep(wait_for)
            except Exception as e:
                logging.error(f"Error fetching tweets for {handle}: {e}")

            # small pause between handles to avoid hammering
            await asyncio.sleep(2)

        await asyncio.sleep(CHECK_INTERVAL)


@discord_client.event
async def on_ready():
    logging.info(f"✅ Bot connected as {discord_client.user} at {datetime.now()}")
    discord_client.loop.create_task(check_tweets())


# ================== RUN BOT ==================
discord_client.run(DISCORD_TOKEN)
