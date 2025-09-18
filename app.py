"""
GTM Reddit Automation - Enhanced with Better Relevance Detection

- Targets eager/desperate business owners, not solution sellers
- Uses pain-point language detection instead of broad keywords
- Filters out promotional content and AI tool spam
- Focuses on emotional indicators of customer retention struggles
- Enhanced subreddit targeting for better prospects
"""

import os
import time
import csv
import requests
import json
import io
from typing import List, Dict, Optional
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import praw
from dotenv import load_dotenv

# Load environment
load_dotenv()

REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "gtm-automation-script/0.1")
REDDIT_USERNAME = os.getenv("REDDIT_USERNAME")
REDDIT_PASSWORD = os.getenv("REDDIT_PASSWORD")
HF_TOKEN = os.getenv("HF_API_KEY")
ZAPIER_WEBHOOK_URL = os.getenv("ZAPIER_WEBHOOK_URL")

# NVIDIA NIM API Configuration
NVIDIA_API_KEY = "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"
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_MODEL = "meta/llama-3.1-8b-instruct"

PAIN_POINT_KEYWORDS = [
    "customers aren't coming back",
    "one-time buyers",
    "can't get repeat sales",
    "people buy once and disappear",
    "struggling with repeat customers",
    "low lifetime value",
    "customers only buy once",
    "nobody comes back",
    "repeat purchase rate",
    "customer churn",
    "losing customers",
    "customers leave after first purchase",
    "single purchase customers",
    "how to get customers back",
    "customers don't return",
    "retention issues"
]

QUESTION_PATTERNS = [
    "how do i get",
    "why don't my customers",
    "what's the best way to",
    "anyone else struggling with",
    "help with",
    "how can i",
    "what should i do",
    "any tips for",
    "struggling to",
    "having trouble with",
    "need advice on",
    "how to improve",
    "why do my customers"
]

# RED FLAGS - Filter these out (solution sellers, spam, irrelevant)
RED_FLAG_PHRASES = [
    "i help", "i offer", "check out my", "book a call", "dm me", "pm me",
    "my service", "my tool", "my agency", "we help", "our solution",
    "link in bio", "visit our", "try our", "use our", "hire me",
    "freelance", "remote job", "hiring", "looking to hire",
    "ai tool", "chatbot", "automation tool", "saas", "software solution",
    "course", "ebook", "masterclass", "webinar", "free download"
]

# Better subreddit targeting - focus on business owner communities
TARGET_SUBREDDITS = [
    "entrepreneur", "ecommerce", "shopify", "smallbusiness", 
    "businessowners", "dropship", "FulfillmentByAmazon",
    "startups", "marketing", "business"
]

RESULT_LIMIT = int(os.getenv("RESULT_LIMIT", "30"))

# HF models (as backup)
HF_SENTIMENT_MODEL = "cardiffnlp/twitter-roberta-base-sentiment-latest"

app = FastAPI(title="GTM Reddit Automation - Enhanced Relevance Detection")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

CSV_FILE = "results.csv"

# Global storage for current session results
current_session_results = []

# Reddit client init
def init_reddit():
    if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
        raise RuntimeError("Missing Reddit credentials in env vars")
    
    # Check if username/password authentication is available for comment posting
    if REDDIT_USERNAME and REDDIT_PASSWORD:
        reddit = praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            username=REDDIT_USERNAME,
            password=REDDIT_PASSWORD,
            user_agent=REDDIT_USER_AGENT
        )
        print("✅ Reddit initialized with username/password (can post comments)")
    else:
        reddit = praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            user_agent=REDDIT_USER_AGENT
        )
        print("⚠️  Reddit initialized read-only (no username/password for comments)")
    
    return reddit

reddit = None
try:
    reddit = init_reddit()
    print("✅ Reddit client initialized successfully")
except Exception as e:
    reddit = None
    print("Warning: Reddit not configured - set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in .env")

# Enhanced rate limiting helpers
last_nvidia_call = 0
last_hf_call = 0
nvidia_requests_count = 0
nvidia_requests_reset_time = time.time()

NVIDIA_MIN_INTERVAL = 1.0
NVIDIA_MAX_PER_MINUTE = 60
HF_MIN_INTERVAL = 1.0

def rate_limit_nvidia():
    global last_nvidia_call, nvidia_requests_count, nvidia_requests_reset_time
    
    current_time = time.time()
    
    if current_time - nvidia_requests_reset_time > 60:
        nvidia_requests_count = 0
        nvidia_requests_reset_time = current_time
    
    if nvidia_requests_count >= NVIDIA_MAX_PER_MINUTE:
        wait_time = 60 - (current_time - nvidia_requests_reset_time)
        if wait_time > 0:
            print(f"NVIDIA rate limit reached, waiting {wait_time:.1f}s until next minute...")
            time.sleep(wait_time + 1)
            nvidia_requests_count = 0
            nvidia_requests_reset_time = time.time()
    
    elapsed = current_time - last_nvidia_call
    if elapsed < NVIDIA_MIN_INTERVAL:
        sleep_time = NVIDIA_MIN_INTERVAL - elapsed
        time.sleep(sleep_time)
    
    last_nvidia_call = time.time()
    nvidia_requests_count += 1

def rate_limit_hf():
    global last_hf_call
    elapsed = time.time() - last_hf_call
    if elapsed < HF_MIN_INTERVAL:
        time.sleep(HF_MIN_INTERVAL - elapsed)
    last_hf_call = time.time()

# NVIDIA NIM API helper
def nvidia_nim_request(prompt: str, max_retries=3) -> str:
    rate_limit_nvidia()
    
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": NVIDIA_MODEL,
        "messages": [
            {
                "role": "user", 
                "content": prompt
            }
        ],
        "temperature": 0.1,
        "top_p": 0.9,
        "max_tokens": 400,
        "stream": False
    }
    
    for attempt in range(max_retries):
        try:
            url = f"{NVIDIA_BASE_URL}/chat/completions"
            resp = requests.post(url, headers=headers, json=payload, timeout=30)
            
            if resp.status_code == 429:
                wait_time = min(5 * (attempt + 1), 30)
                print(f"NVIDIA rate limited (429), waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
                
            if resp.status_code == 503:
                wait_time = min(10 * (attempt + 1), 45)
                print(f"NVIDIA service unavailable (503), waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
                
            if resp.status_code == 401:
                raise RuntimeError("Invalid NVIDIA API key")
                
            if resp.status_code != 200:
                print(f"NVIDIA API error {resp.status_code}: {resp.text}")
                if attempt == max_retries - 1:
                    raise RuntimeError(f"NVIDIA API error: {resp.status_code} - {resp.text}")
                time.sleep(3)
                continue
                
            data = resp.json()
            if "choices" in data and data["choices"]:
                content = data["choices"][0]["message"]["content"]
                print(f"✓ NVIDIA NIM analysis successful")
                return content
            else:
                raise RuntimeError("No valid response from NVIDIA NIM")
                
        except requests.exceptions.Timeout:
            print(f"NVIDIA request timeout (attempt {attempt + 1})")
            if attempt == max_retries - 1:
                raise RuntimeError("NVIDIA API timeout")
            time.sleep(5)
            
        except requests.exceptions.RequestException as e:
            print(f"NVIDIA request error: {str(e)}")
            if attempt == max_retries - 1:
                raise RuntimeError(f"NVIDIA API request failed: {str(e)}")
            time.sleep(3)
    
    raise RuntimeError("Max retries exceeded for NVIDIA NIM API")

# BALANCED PRE-FILTERING - Less aggressive, more opportunity-focused
def pre_filter_content(title: str, content: str, author: str = None) -> Dict:
    """
    Pre-filter content to catch obvious spam while allowing potential prospects through
    Returns: {"should_analyze": bool, "reason": str, "quick_score": float}
    """
    full_text = f"{title} {content}".lower().strip()
    
    # Skip if too short or empty
    if len(full_text) < 20:  # Reduced from 30
        return {"should_analyze": False, "reason": "too_short", "quick_score": 0.0}
    
    # RED FLAG CHECK - Only block obvious spam (raised threshold)
    red_flag_count = sum(1 for phrase in RED_FLAG_PHRASES if phrase in full_text)
    if red_flag_count >= 3:  # Raised from 2 to 3
        return {"should_analyze": False, "reason": "multiple_red_flags", "quick_score": 0.0}
    
    # More specific solution-seller filtering - only block obvious cases
    obvious_sellers = ["book a call", "dm me for", "pm me for", "hire me", "our agency"]
    if any(phrase in full_text for phrase in obvious_sellers):
        return {"should_analyze": False, "reason": "solution_seller", "quick_score": 0.0}
    
    # Filter out job posts - more specific
    job_indicators = ["remote job", "we're hiring", "job opening", "apply now", "send resume"]
    if any(phrase in full_text for phrase in job_indicators):
        return {"should_analyze": False, "reason": "job_posting", "quick_score": 0.0}
    
    # Filter out AI tool spam - more specific
    ai_spam = ["new ai tool", "ai chatbot", "check out this tool", "try this automation"]
    if any(phrase in full_text for phrase in ai_spam):
        return {"should_analyze": False, "reason": "ai_tool_spam", "quick_score": 0.0}
    
    # POSITIVE SIGNALS - Look for pain point language
    pain_score = 0
    for pain_phrase in PAIN_POINT_KEYWORDS:
        if pain_phrase in full_text:
            pain_score += 2
    
    # Look for question patterns (indicates genuine need)
    question_score = 0
    for question_pattern in QUESTION_PATTERNS:
        if question_pattern in full_text:
            question_score += 3
    
    # Look for emotional frustration indicators
    frustration_words = [
        "struggling", "frustrated", "stuck", "confused", "worried", 
        "failing", "not working", "terrible", "awful", "disaster",
        "help", "desperate", "lost", "clueless", "problem", "issue"
    ]
    emotion_score = sum(1 for word in frustration_words if word in full_text)
    
    # Business context words (good signals)
    business_words = [
        "customers", "sales", "revenue", "business", "ecommerce", 
        "shopify", "store", "marketing", "conversion", "retention"
    ]
    business_score = sum(1 for word in business_words if word in full_text)
    
    total_score = pain_score + question_score + (emotion_score * 1.5) + (business_score * 0.5)
    
    # MUCH LOWER THRESHOLD - Let more through for AI analysis
    should_analyze = total_score >= 2.0  # Lowered from 5 to 2
    
    return {
        "should_analyze": should_analyze,
        "reason": f"pain:{pain_score}_question:{question_score}_emotion:{emotion_score}_business:{business_score}",
        "quick_score": min(total_score / 8, 1.0)  # Normalize to 0-1
    }

# ENHANCED RELEVANCE CHECKING - Focus on frustrated prospects
def check_relevance_with_nvidia(title: str, content: str, platform: str = "reddit") -> Dict:
    """
    Enhanced relevance detection focused on needy business owners, not educators/sellers
    """
    
    full_text = f"Title: {title}\nContent: {content}".strip()
    
    # Pre-filter first
    pre_filter = pre_filter_content(title, content)
    if not pre_filter["should_analyze"]:
        return {
            "relevance_score": pre_filter["quick_score"],
            "is_relevant": False,
            "intent": "filtered_out",
            "engagement_suggestion": "",
            "filter_reason": pre_filter["reason"]
        }
    
    platform_context = "Reddit post" if platform == "reddit" else "Post"
    
    # COMPLETELY REWRITTEN PROMPT - Focus on frustration and genuine problems
    prompt = f"""You are a lead qualification expert for customer retention marketing services.

Analyze this {platform_context} to identify if this is a needy BUSINESS OWNER with customer retention problems (not someone selling solutions or sharing tips):

{full_text[:800]}

ONLY mark as highly relevant (score > 0.7) if the person is:
1. A business owner expressing NEED about customers not coming back
2. Asking for HELP with repeat purchases or customer retention 
3. Complaining about low customer lifetime value or one-time buyers
4. Sounds genuinely STUCK or WORRIED about their business metrics

Mark as moderately relevant (score 0.5-0.7) if:
- They mention customer retention challenges but aren't emotional about it
- They're asking general business questions that might relate to retention
- They mention customer behavior issues without clear frustration

IMMEDIATELY mark as irrelevant (score < 0.3) if:
- They're selling/promoting tools, services, or courses
- It's about hiring, jobs, or recruiting  
- They're sharing tips or advice (not asking for help)
- It's about AI tools, chatbots, or software recommendations
- They sound like a marketing expert or consultant
- Too much promotional language or links

Look for emotional language like: "struggling", "frustrated", "not working", "terrible results", "desperate", "stuck", "worried", "failing"

Return ONLY this JSON format:
{{
    "relevance_score": <0.0 to 1.0>,
    "is_relevant": <true/false>,
    "intent": "<frustrated_owner/asking_for_help/solution_seller/spam>",
    "engagement_suggestion": "<empathetic comment if relevant, empty if not>"
}}

Focus on EMOTIONAL TONE over keywords. A frustrated Shopify owner saying "my customers only buy once then disappear" is perfect. Someone sharing "5 tips to increase retention" is not."""

    try:
        response = nvidia_nim_request(prompt)
        
        # Clean up response
        response = response.strip()
        start_idx = response.find('{')
        end_idx = response.rfind('}') + 1
        
        if start_idx != -1 and end_idx != -1:
            json_str = response[start_idx:end_idx]
        else:
            json_str = response
            
        result = json.loads(json_str)
        
        # Validate and set defaults
        result.setdefault("relevance_score", 0.0)
        result.setdefault("is_relevant", False)
        result.setdefault("intent", "unknown")
        result.setdefault("engagement_suggestion", "")
        
        # Ensure relevance_score is float between 0 and 1
        try:
            score = float(result["relevance_score"])
            result["relevance_score"] = max(0.0, min(1.0, score))
        except:
            result["relevance_score"] = 0.0
            
        # Ensure boolean
        if isinstance(result["is_relevant"], str):
            result["is_relevant"] = result["is_relevant"].lower() == 'true'
            
        return result
        
    except Exception as e:
        print(f"NVIDIA NIM analysis failed: {e}")
        
        # Enhanced fallback based on pre-filter score
        fallback_score = pre_filter["quick_score"]
        
        # Boost score if we see clear frustration + question patterns
        if any(word in full_text.lower() for word in ["struggling", "frustrated", "help", "how do i"]):
            if any(phrase in full_text.lower() for phrase in PAIN_POINT_KEYWORDS[:5]):
                fallback_score = min(fallback_score + 0.3, 0.9)
        
        return {
            "relevance_score": fallback_score,
            "is_relevant": fallback_score >= 0.7,
            "intent": "fallback_analysis",
            "engagement_suggestion": ""
        }

# HF helper calls
HF_API_URL = "https://api-inference.huggingface.co/models/"
HF_HEADERS = {"Authorization": f"Bearer {HF_TOKEN}"} if HF_TOKEN else {}

def hf_request(model: str, payload: Dict, timeout=30, max_retries=3) -> Dict:
    rate_limit_hf()
    
    url = HF_API_URL + model
    
    for attempt in range(max_retries):
        try:
            resp = requests.post(url, headers=HF_HEADERS, json=payload, timeout=timeout)
            
            if resp.status_code == 503:
                wait_time = min(5 * (attempt + 1), 20)
                print(f"HF model loading, waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
                
            if resp.status_code == 429:
                wait_time = min(2 ** attempt, 30)
                print(f"HF rate limited, waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
                
            if resp.status_code != 200:
                if attempt == max_retries - 1:
                    print(f"HF inference error: {resp.status_code} - {resp.text}")
                    raise RuntimeError(f"HF inference error: {resp.status_code} - {resp.text}")
                time.sleep(2 ** attempt)
                continue
                
            return resp.json()
            
        except requests.exceptions.RequestException as e:
            if attempt == max_retries - 1:
                raise RuntimeError(f"HF request failed: {str(e)}")
            time.sleep(2 ** attempt)
    
    raise RuntimeError("Max retries exceeded for HF API")

def sentiment_analysis(text: str) -> Dict:
    if not text or len(text.strip()) < 10:
        return {"label": "NEUTRAL", "score": 0.0}
    
    try:
        truncated_text = text[:500]
        payload = {"inputs": truncated_text}
        out = hf_request(HF_SENTIMENT_MODEL, payload)
        if isinstance(out, list) and out and isinstance(out[0], dict):
            return out[0]
    except Exception as e:
        print(f"Sentiment analysis failed: {e}")
    
    return {"label": "NEUTRAL", "score": 0.0}

# Post model
class Post(BaseModel):
    post_id: str
    platform: str
    community: Optional[str]
    author: Optional[str]
    title: Optional[str]
    content: Optional[str]
    link: Optional[str]
    timestamp: Optional[str]
    upvotes: Optional[int] = None
    comments: Optional[int] = None

# Enhanced keyword matching - focus on pain points
def contains_pain_point_language(text: str) -> bool:
    if not text:
        return False
    
    text_lower = text.lower()
    
    # Check for pain point keywords
    pain_found = any(phrase in text_lower for phrase in PAIN_POINT_KEYWORDS)
    
    # Check for question patterns
    question_found = any(pattern in text_lower for pattern in QUESTION_PATTERNS)
    
    # Need either strong pain language OR question pattern
    return pain_found or question_found

# CSV writer
def save_to_csv(post: dict):
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "platform", "community", "post_id", "author", "title", "content",
            "nvidia_relevance_score", "is_relevant", "intent", 
            "sentiment_label", "sentiment_score",
            "link", "timestamp", "upvotes", "comments", 
            "engagement_suggestion", "filter_reason"
        ])
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            "platform": post["platform"],
            "community": post["community"],
            "post_id": post["post_id"],
            "author": post["author"],
            "title": post["title"],
            "content": post["content"],
            "nvidia_relevance_score": post["nvidia_analysis"]["relevance_score"],
            "is_relevant": post["nvidia_analysis"]["is_relevant"],
            "intent": post["nvidia_analysis"]["intent"],
            "sentiment_label": post["sentiment"]["label"],
            "sentiment_score": post["sentiment"]["score"],
            "link": post["link"],
            "timestamp": post["timestamp"],
            "upvotes": post.get("upvotes"),
            "comments": post.get("comments"),
            "engagement_suggestion": post["nvidia_analysis"]["engagement_suggestion"],
            "filter_reason": post["nvidia_analysis"].get("filter_reason", "")
        })

# Core processing
def process_post(post: Post) -> Dict:
    try:
        nvidia_analysis = check_relevance_with_nvidia(
            post.title or "", 
            post.content or "", 
            post.platform
        )
    except Exception as e:
        print(f"NVIDIA analysis failed for post {post.post_id}: {e}")
        nvidia_analysis = {
            "relevance_score": 0.0,
            "is_relevant": False,
            "intent": "analysis_failed",
            "engagement_suggestion": ""
        }

    # Get sentiment as additional context
    try:
        full_text = "\n".join(filter(None, [post.title or "", post.content or ""]))
        sentiment_out = sentiment_analysis(full_text)
    except Exception as e:
        print(f"Sentiment analysis failed for post {post.post_id}: {e}")
        sentiment_out = {"label": "NEUTRAL", "score": 0.0}

    payload = {
        "platform": post.platform,
        "community": post.community,
        "post_id": post.post_id,
        "author": post.author,
        "title": post.title,
        "content": post.content,
        "link": post.link,
        "timestamp": post.timestamp,
        "upvotes": post.upvotes,
        "comments": post.comments,
        "nvidia_analysis": nvidia_analysis,
        "sentiment": sentiment_out
    }

# Store in session results instead of automatically saving to CSV
    # Only save if moderately relevant (lowered threshold)
    # CSV saving is now handled by the download endpoint
    # if nvidia_analysis.get("relevance_score", 0.0) >= 0.6 or nvidia_analysis.get("is_relevant", False):
    #     try:
    #         save_to_csv(payload)
    #     except PermissionError:
    #         print(f"Warning: Could not save to CSV (permission denied)")
    #     except Exception as e:
    #         print(f"Warning: CSV save error: {e}")

    return payload

# ENHANCED REDDIT CRAWLING - Better subreddit targeting and search terms
def crawl_reddit_once(limit=5) -> List[Dict]:
    if reddit is None:
        raise RuntimeError("Reddit client not initialized. Check REDDIT credentials in .env")

    results = []
    
    # More specific search queries focused on problems
    search_queries = [
        "customers only buy once",
        "repeat customers struggling",
        "customer retention help",
        "one-time buyers problem",
        "customers don't come back"
    ]
    
    print(f"🔍 Searching Reddit with enhanced targeting...")
    
    for subreddit_name in TARGET_SUBREDDITS:
        if len(results) >= limit * 3:
            break
            
        try:
            subreddit = reddit.subreddit(subreddit_name)
            print(f"📊 Searching r/{subreddit_name}")
            
            for query in search_queries[:2]:  # Limit queries per subreddit
                if len(results) >= limit * 3:
                    break
                    
                try:
                    for submission in subreddit.search(query, sort='new', limit=10):
                        if len(results) >= limit * 3:
                            break
                            
                        post_id = f"t3_{submission.id}"
                        title = submission.title or ""
                        content = submission.selftext or ""
                        full_text = f"{title}\n{content}".strip()
                        
                        # Enhanced pre-filtering
                        if len(full_text) < 40:
                            continue
                            
                        # Must contain pain point language or question patterns
                        if not contains_pain_point_language(full_text):
                            continue
                        
                        # Additional Reddit-specific filtering
                        if any(word in full_text.lower() for word in ["removed", "[deleted]", "[removed]"]):
                            continue

                        post = Post(
                            post_id=post_id,
                            platform="reddit",
                            community=submission.subreddit.display_name,
                            author=str(submission.author) if submission.author else None,
                            title=title,
                            content=content,
                            link=f"https://reddit.com{submission.permalink}",
                            timestamp=datetime.fromtimestamp(submission.created_utc, tz=timezone.utc).isoformat(),
                            upvotes=getattr(submission, 'score', None),
                            comments=getattr(submission, 'num_comments', None)
                        )
                        results.append(post)
                        
                except Exception as e:
                    print(f"Search error for query '{query}' in r/{subreddit_name}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error accessing subreddit r/{subreddit_name}: {e}")
            continue

    # Also search for hot posts in key subreddits with manual filtering
    priority_subreddits = ["entrepreneur", "ecommerce", "shopify"]
    
    for subreddit_name in priority_subreddits:
        if len(results) >= limit * 3:
            break
            
        try:
            subreddit = reddit.subreddit(subreddit_name)
            
            # Get recent hot posts and filter manually
            for submission in subreddit.hot(limit=15):
                if len(results) >= limit * 3:
                    break
                    
                post_id = f"t3_{submission.id}"
                title = submission.title or ""
                content = submission.selftext or ""
                full_text = f"{title}\n{content}".strip()
                
                # Skip if we already have this post
                if any(r.post_id == post_id for r in results):
                    continue
                
                # Must contain pain point language
                if not contains_pain_point_language(full_text):
                    continue
                
                # Additional quality checks
                if len(full_text) < 40:
                    continue
                    
                if any(word in full_text.lower() for word in ["removed", "[deleted]", "[removed]"]):
                    continue

                post = Post(
                    post_id=post_id,
                    platform="reddit",
                    community=submission.subreddit.display_name,
                    author=str(submission.author) if submission.author else None,
                    title=title,
                    content=content,
                    link=f"https://reddit.com{submission.permalink}",
                    timestamp=datetime.fromtimestamp(submission.created_utc, tz=timezone.utc).isoformat(),
                    upvotes=getattr(submission, 'score', None),
                    comments=getattr(submission, 'num_comments', None)
                )
                results.append(post)
                
        except Exception as e:
            print(f"Error getting hot posts from r/{subreddit_name}: {e}")

    return results

# REDDIT-ONLY CRAWL with better filtering and deduplication
def crawl_reddit_enhanced(reddit_limit=10) -> List[Dict]:
    all_results = []
    
    # Get Reddit posts
    try:
        reddit_posts = crawl_reddit_once(reddit_limit * 3)  # Get more to account for duplicates
        print(f"Got {len(reddit_posts)} Reddit candidates")
        all_results.extend(reddit_posts)
    except Exception as e:
        print(f"Reddit crawling failed: {e}")
        return []
    
    if not all_results:
        return []
    
    # DEDUPLICATION: Remove duplicate posts by post_id
    seen_post_ids = set()
    unique_posts = []
    for post in all_results:
        if post.post_id not in seen_post_ids:
            unique_posts.append(post)
            seen_post_ids.add(post.post_id)
    
    print(f"Total candidates after deduplication: {len(unique_posts)} (removed {len(all_results) - len(unique_posts)} duplicates)")
    
    # Process posts and filter by relevance
    high_quality_posts = []
    reddit_count = 0
    
    for post in unique_posts:
        if reddit_count >= reddit_limit:
            break
            
        try:
            processed = process_post(post)
            
            # Only take the best prospects
            relevance_score = processed["nvidia_analysis"].get("relevance_score", 0.0)
            is_relevant = processed["nvidia_analysis"].get("is_relevant", False)
            intent = processed["nvidia_analysis"].get("intent", "")
            
            # Only include if moderately relevant
            if (relevance_score >= 0.6 or is_relevant) and intent not in ["solution_seller", "spam"]:
                high_quality_posts.append(processed)
                reddit_count += 1
                    
                print(f"✅ 📊 GOOD PROSPECT (score: {relevance_score:.2f}, intent: {intent}): {(post.title or post.content or '')[:60]}...")
            else:
                filter_reason = processed["nvidia_analysis"].get("filter_reason", "low_score")
                print(f"❌ 📊 Filtered out (score: {relevance_score:.2f}, intent: {intent}, reason: {filter_reason})")
                
        except Exception as e:
            print(f"Error processing post {getattr(post, 'post_id', 'unknown')}: {e}")

    print(f"🎯 FINAL RESULTS: {len(high_quality_posts)} GOOD PROSPECTS from Reddit")
    return high_quality_posts

@app.get("/health")
def health():
    return {
        "status": "ok", 
        "time": datetime.now(timezone.utc).isoformat(),
        "nvidia_enabled": bool(NVIDIA_API_KEY),
        "reddit_enabled": reddit is not None,
        "hf_enabled": bool(HF_TOKEN),
        "pain_point_keywords": len(PAIN_POINT_KEYWORDS),
        "question_patterns": len(QUESTION_PATTERNS),
        "red_flag_phrases": len(RED_FLAG_PHRASES),
        "target_subreddits": TARGET_SUBREDDITS,
        "platform": "Reddit Only"
    }

@app.get("/crawl")
def crawl_endpoint():
    """Main crawl endpoint - Reddit only"""
    global current_session_results
    try:
        high_quality_posts = crawl_reddit_enhanced(reddit_limit=10)
        
        # Store results in session for CSV download
        current_session_results = high_quality_posts
        
        return {
            "status": "ok", 
            "total_good_prospects": len(high_quality_posts),
            "reddit_prospects": len(high_quality_posts),
            "enhanced_filtering": True,
            "min_relevance_threshold": 0.6,
            "platform": "Reddit Only",
            "processed": high_quality_posts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/crawl/reddit")
def crawl_reddit_endpoint():
    """Crawl only Reddit with enhanced targeting"""
    global current_session_results
    try:
        reddit_posts = crawl_reddit_once(limit=5)
        high_quality_posts = []
        
        for post in reddit_posts:
            try:
                processed = process_post(post)
                relevance_score = processed["nvidia_analysis"].get("relevance_score", 0.0)
                is_relevant = processed["nvidia_analysis"].get("is_relevant", False)
                intent = processed["nvidia_analysis"].get("intent", "")
                
                if (relevance_score >= 0.6 or is_relevant) and intent not in ["solution_seller", "spam"]:
                    high_quality_posts.append(processed)
            except Exception as e:
                print(f"Error processing Reddit post: {e}")
        
        # Store results in session for CSV download
        current_session_results = high_quality_posts
        
        return {
            "status": "ok",
            "platform": "reddit",
            "enhanced_targeting": True,
            "target_subreddits": TARGET_SUBREDDITS,
            "good_prospects": len(high_quality_posts),
            "processed": high_quality_posts
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Comment request model
class CommentRequest(BaseModel):
    post_id: str
    comment_text: str

# Reminder request model
class ReminderRequest(BaseModel):
    selected_post_ids: List[str]
    message: Optional[str] = "Follow up on these prospects"

@app.get("/", response_class=HTMLResponse)
def web_ui(request: Request):
    """Serve the web UI for Reddit prospects"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/comment")
def post_comment(comment_request: CommentRequest):
    """Post a comment to Reddit and return success status"""
    if reddit is None:
        raise HTTPException(status_code=500, detail="Reddit client not configured")
    
    # Check if Reddit client has authentication for posting
    if not REDDIT_USERNAME or not REDDIT_PASSWORD:
        raise HTTPException(
            status_code=403, 
            detail="Login required: Add REDDIT_USERNAME and REDDIT_PASSWORD to .env file to post comments"
        )
    
    try:
        # Get the Reddit submission
        submission = reddit.submission(comment_request.post_id.replace('t3_', ''))
        
        # Post the comment
        comment = submission.reply(comment_request.comment_text)
        
        return {
            "status": "success",
            "message": "Comment posted successfully",
            "comment_id": comment.id,
            "comment_url": f"https://reddit.com{comment.permalink}"
        }
    except Exception as e:
        error_msg = str(e).lower()
        
        # Provide specific error messages for common issues
        if "403" in error_msg or "forbidden" in error_msg:
            detail = "Authentication failed: Please check your Reddit username/password in .env file"
        elif "401" in error_msg or "unauthorized" in error_msg:
            detail = "Login required: Reddit username/password not configured or invalid"
        elif "429" in error_msg or "rate limit" in error_msg:
            detail = "Rate limited: Too many requests. Please wait before trying again"
        elif "deleted" in error_msg or "removed" in error_msg:
            detail = "Cannot comment: Post has been deleted or removed"
        elif "archived" in error_msg:
            detail = "Cannot comment: Post is archived"
        elif "locked" in error_msg:
            detail = "Cannot comment: Post is locked"
        else:
            detail = f"Failed to post comment: {str(e)}"
            
        print(f"Error posting comment: {e}")
        raise HTTPException(status_code=500, detail=detail)

@app.post("/send-reminder")
def send_reminder(reminder_request: ReminderRequest):
    """Send reminder to Slack via Zapier webhook for selected prospects"""
    global current_session_results
    
    if not ZAPIER_WEBHOOK_URL:
        raise HTTPException(status_code=500, detail="Zapier webhook URL not configured. Add ZAPIER_WEBHOOK_URL to .env file")
    
    if not reminder_request.selected_post_ids:
        raise HTTPException(status_code=400, detail="No posts selected for reminder")
    
    if not current_session_results:
        raise HTTPException(status_code=404, detail="No session results available. Please run a search first.")
    
    # Find selected posts from current session results
    selected_prospects = []
    for result in current_session_results:
        if result.get("post_id") in reminder_request.selected_post_ids:
            selected_prospects.append(result)
    
    if not selected_prospects:
        raise HTTPException(status_code=404, detail="No matching posts found in current session")
    
    # Create a single formatted message with all prospect details
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    high_priority_count = len([p for p in selected_prospects if p.get("nvidia_analysis", {}).get("relevance_score", 0) >= 0.85])
    
    # Build the message content
    message_parts = [
        "🔔 *Reddit Prospects Reminder*",
        f"📊 *Selected:* {len(selected_prospects)} prospects",
        f"📈 *High Priority:* {high_priority_count} (score ≥ 0.85)",
        f"⏰ *Time:* {timestamp}",
        "",
        "*Prospect Details:*"
    ]
    
    # Add each prospect's details
    for i, prospect in enumerate(selected_prospects, 1):
        nvidia_analysis = prospect.get("nvidia_analysis", {})
        
        # Clean and prepare content
        title = (prospect.get("title") or "No title").strip()
        content = (prospect.get("content") or "No content").strip()
        
        # Truncate for readability
        if len(title) > 100:
            title = title[:97] + "..."
        if len(content) > 200:
            content = content[:197] + "..."
            
        engagement_suggestion = nvidia_analysis.get("engagement_suggestion", "")
        if len(engagement_suggestion) > 150:
            engagement_suggestion = engagement_suggestion[:147] + "..."
        
        relevance_score = round(nvidia_analysis.get("relevance_score", 0.0), 2)
        author = prospect.get("author", "Unknown")
        community = prospect.get("community", "Unknown")
        intent = nvidia_analysis.get("intent", "Unknown")
        link = prospect.get("link", "")
        
        # Format each prospect
        prospect_text = [
            f"**{i}.** **r/{community}** | 🎯 Score: {relevance_score}",
            f"👤 *Author:* {author} | *Intent:* {intent}",
            f"📝 *Title:* {title}",
            f"💬 *Content:* {content}"
        ]
        
        if engagement_suggestion:
            prospect_text.append(f"💡 *Suggestion:* {engagement_suggestion}")
        
        prospect_text.append(f"🔗 <{link}|View Post>")
        prospect_text.append("---")
        
        message_parts.extend(prospect_text)
    
    # Add footer
    message_parts.append("💼 *Next Steps:* Review and engage with these potential customers")
    
    # Join all parts into a single message
    full_message = "\n".join(message_parts)
    
    # Prepare webhook data - using the same field names as our test script
    webhook_data = {
        "text": full_message,
        "total_prospects": len(selected_prospects),
        "high_priority_count": high_priority_count,
        "timestamp": timestamp,
        "selected_count": len(selected_prospects)
    }
    
    # Debug output
    print(f"🔍 DEBUG: Sending webhook to {ZAPIER_WEBHOOK_URL}")
    print(f"📦 DEBUG: Data keys: {list(webhook_data.keys())}")
    print(f"📊 DEBUG: Total prospects: {webhook_data['total_prospects']}")
    print(f"📈 DEBUG: High priority: {webhook_data['high_priority_count']}")
    print(f"📝 DEBUG: Message length: {len(full_message)}")
    
    # Send the message to Zapier webhook
    try:
        response = requests.post(
            ZAPIER_WEBHOOK_URL,
            json=webhook_data,
            timeout=30,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            print(f"✅ Successfully sent {len(selected_prospects)} prospects to Slack")
            return {
                "status": "success",
                "message": f"Reminder sent successfully for {len(selected_prospects)} prospects",
                "prospects_count": len(selected_prospects),
                "high_priority_count": high_priority_count,
                "webhook_response": "OK"
            }
        else:
            print(f"❌ Zapier webhook error: {response.status_code} - {response.text}")
            raise HTTPException(
                status_code=500, 
                detail=f"Zapier webhook failed with status {response.status_code}: {response.text[:200]}"
            )
            
    except requests.exceptions.Timeout:
        raise HTTPException(status_code=500, detail="Zapier webhook request timed out")
    except requests.exceptions.RequestException as e:
        print(f"❌ Zapier webhook request error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send webhook: {str(e)}")
    except Exception as e:
        print(f"❌ Unexpected error sending reminder: {e}")
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")

@app.get("/download-csv")
def download_csv():
    """Download current session results as CSV"""
    global current_session_results
    
    if not current_session_results:
        raise HTTPException(status_code=404, detail="No results available to download. Please run a search first.")
    
    # Create CSV in memory
    output = io.StringIO()
    fieldnames = [
        "platform", "community", "post_id", "author", "title", "content",
        "nvidia_relevance_score", "is_relevant", "intent", 
        "sentiment_label", "sentiment_score",
        "link", "timestamp", "upvotes", "comments", 
        "engagement_suggestion", "filter_reason"
    ]
    
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    def clean_text(text):
        """Clean and validate text fields for CSV"""
        if text is None:
            return ""
        if isinstance(text, (int, float, bool)):
            return str(text)
        # Remove problematic characters and normalize whitespace
        text = str(text).replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
        # Replace multiple spaces with single space
        text = ' '.join(text.split())
        # Remove any remaining control characters
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
        return text.strip()
    
    for i, result in enumerate(current_session_results):
        try:
            # Validate that result has required structure
            if not isinstance(result, dict):
                print(f"Warning: Skipping invalid result at index {i}: not a dictionary")
                continue
                
            nvidia_analysis = result.get("nvidia_analysis", {})
            sentiment = result.get("sentiment", {})
            
            row_data = {
                "platform": clean_text(result.get("platform", "")),
                "community": clean_text(result.get("community", "")),
                "post_id": clean_text(result.get("post_id", "")),
                "author": clean_text(result.get("author", "")),
                "title": clean_text(result.get("title", "")),
                "content": clean_text(result.get("content", "")),
                "nvidia_relevance_score": nvidia_analysis.get("relevance_score", 0.0),
                "is_relevant": nvidia_analysis.get("is_relevant", False),
                "intent": clean_text(nvidia_analysis.get("intent", "")),
                "sentiment_label": clean_text(sentiment.get("label", "NEUTRAL")),
                "sentiment_score": sentiment.get("score", 0.0),
                "link": clean_text(result.get("link", "")),
                "timestamp": clean_text(result.get("timestamp", "")),
                "upvotes": result.get("upvotes", 0),
                "comments": result.get("comments", 0),
                "engagement_suggestion": clean_text(nvidia_analysis.get("engagement_suggestion", "")),
                "filter_reason": clean_text(nvidia_analysis.get("filter_reason", ""))
            }
            
            writer.writerow(row_data)
            
        except Exception as e:
            print(f"Warning: Error processing result at index {i}: {e}")
            # Write a placeholder row to maintain row numbering
            writer.writerow({
                "platform": "error",
                "community": "error", 
                "post_id": f"error_row_{i}",
                "author": "data_processing_error",
                "title": f"Error processing row {i}",
                "content": str(e),
                "nvidia_relevance_score": 0.0,
                "is_relevant": False,
                "intent": "error",
                "sentiment_label": "ERROR",
                "sentiment_score": 0.0,
                "link": "",
                "timestamp": "",
                "upvotes": 0,
                "comments": 0,
                "engagement_suggestion": "",
                "filter_reason": "processing_error"
            })
            continue
    
    output.seek(0)
    csv_content = output.getvalue()
    output.close()
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"reddit_prospects_{timestamp}.csv"
    
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.get("/test-keywords")
def test_keywords_endpoint():
    """Test endpoint to see what keywords and patterns are being used"""
    return {
        "pain_point_keywords": PAIN_POINT_KEYWORDS[:10],  # Show first 10
        "question_patterns": QUESTION_PATTERNS[:10],
        "red_flag_phrases": RED_FLAG_PHRASES[:10],
        "target_subreddits": TARGET_SUBREDDITS,
        "filtering_strategy": "Focus on frustrated business owners asking for help, filter out solution sellers and spam",
        "platform": "Reddit Only"
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting GTM Reddit Automation (Reddit Only)...")
    print("🎯 TARGETING STRATEGY:")
    print(f"   • {len(PAIN_POINT_KEYWORDS)} pain-point keywords")
    print(f"   • {len(QUESTION_PATTERNS)} question patterns")
    print(f"   • {len(RED_FLAG_PHRASES)} red-flag filters")
    print(f"   • {len(TARGET_SUBREDDITS)} targeted subreddits")
    print(f"✅ Reddit enabled: {reddit is not None}")
    print(f"✅ NVIDIA NIM enabled: {bool(NVIDIA_API_KEY)}")
    print(f"✅ HuggingFace enabled: {bool(HF_TOKEN)}")
    print("🔍 Focusing on FRUSTRATED BUSINESS OWNERS in Reddit!")
    print("")
    print("🌐 Starting web server...")
    print("📱 Open your browser and go to: http://localhost:8000")
    print("")
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
