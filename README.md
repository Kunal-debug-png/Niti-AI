# Reddit Prospects Dashboard - AI-Powered Lead Generation

A sophisticated FastAPI-based web application that automatically discovers high-quality business prospects on Reddit who are struggling with customer retention issues. This tool uses advanced AI analysis to identify frustrated business owners who need help with repeat customers and customer lifetime value.

## 🎯 What This Tool Does

This application automatically:
- **Searches Reddit** for business owners expressing frustration about customer retention
- **Filters out spam** and solution sellers using AI-powered relevance detection
- **Analyzes content** using NVIDIA NIM API (Llama 3.1) for sophisticated intent recognition
- **Identifies high-quality prospects** with emotional language and genuine business problems
- **Provides engagement suggestions** for each prospect
- **Sends automated alerts** to Slack via Zapier when prospects are found
- **Allows direct commenting** on Reddit posts from the dashboard

## 🚀 Key Features

### AI-Powered Prospect Detection
- **NVIDIA NIM Integration**: Uses Meta's Llama 3.1-8B model for advanced text analysis
- **Emotional Intent Analysis**: Detects frustration, desperation, and genuine business problems
- **Multi-layer Filtering**: Pre-filters spam, then AI analyzes remaining content
- **Relevance Scoring**: 0-1 scale scoring with confidence levels

### Smart Targeting
- **Pain-Point Keywords**: 16+ specific customer retention problems
- **Question Patterns**: 13+ question formats indicating genuine need
- **Red Flag Filtering**: Automatically excludes solution sellers and spam
- **Subreddit Targeting**: Focuses on 10 high-value business owner communities

### User Interface
- **Real-time Dashboard**: Modern web interface with live updates
- **Bulk Actions**: Select multiple prospects for batch operations
- **CSV Export**: Download prospects with full analysis data
- **Direct Commenting**: Post comments directly from the dashboard
- **Tooltips**: Hover to see full post content

### Integration & Automation
- **Slack Integration**: Send prospect alerts via Zapier webhooks
- **Reddit API**: Full read/write access with proper rate limiting
- **CSV Export**: Comprehensive data export with all analysis fields

## 🛠 Installation & Setup

### Prerequisites
- Python 3.8+
- Reddit Developer Account
- NVIDIA NIM API Access
- HuggingFace Account (optional)
- Zapier Account (for Slack integration)

### 1. Clone and Setup
```bash
git clone <repository-url>
cd reddit-prospects-dashboard
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Configuration

Create a `.env` file in the project root:

```env
# Reddit API Credentials (Required)
REDDIT_CLIENT_ID=your_reddit_client_id
REDDIT_CLIENT_SECRET=your_reddit_client_secret
REDDIT_USER_AGENT=your_app_name/1.0
REDDIT_USERNAME=your_reddit_username
REDDIT_PASSWORD=your_reddit_password

# NVIDIA NIM API (Required for AI analysis)
NVIDIA_API_KEY=nvapi-your_nvidia_api_key

# HuggingFace API (Optional - for sentiment analysis backup)
HF_API_KEY=hf_your_huggingface_token

# Zapier Integration (Optional - for Slack alerts)
ZAPIER_WEBHOOK_URL=https://hooks.zapier.com/hooks/catch/your_webhook_url

# Optional Settings
RESULT_LIMIT=30
```

## 🔑 Getting Your API Keys

### Reddit API Setup
1. Go to [Reddit App Preferences](https://www.reddit.com/prefs/apps)
2. Click "Create App" or "Create Another App"
3. Choose "script" type
4. Fill in:
   - **Name**: Your app name
   - **Description**: Brief description
   - **About URL**: Can be blank
   - **Redirect URI**: `http://localhost:8000` (required but not used)
5. Copy the **Client ID** (under app name) and **Client Secret**
6. Your **User Agent** should be: `your_app_name/1.0`
7. Use your Reddit username and password for posting capabilities

### NVIDIA NIM API Setup
1. Visit [NVIDIA Developer Portal](https://developer.nvidia.com/)
2. Create a free account or sign in
3. Navigate to "AI Foundation Models" → "API Catalog"
4. Find "Meta Llama 3.1 8B Instruct" model
5. Click "Get API Key" and generate your key
6. The key format is: `nvapi-xxxxxxxxx`

**Note**: NVIDIA NIM offers free tier with generous limits for testing.

### HuggingFace API (Optional)
1. Create account at [HuggingFace](https://huggingface.co/)
2. Go to Settings → Access Tokens
3. Create a new token with "Read" permissions
4. Format: `hf_xxxxxxxxx`

### Zapier Integration Setup

#### Step 1: Create Zapier Webhook
1. Log into [Zapier](https://zapier.com/)
2. Create a new Zap
3. Choose "Webhooks by Zapier" as trigger
4. Select "Catch Hook" trigger event
5. Copy the webhook URL (format: `https://hooks.zapier.com/hooks/catch/xxxxx/yyyyy`)

#### Step 2: Configure Slack Integration
1. In the same Zap, add Slack as the action app
2. Choose "Send Channel Message" or "Send Direct Message"
3. Connect your Slack workspace
4. Configure the message format:
   - **Channel**: Choose your channel (e.g., #leads, #prospects)
   - **Message Text**: Use `{{text}}` from webhook data
   - **Username**: Set to "Reddit Prospects Bot" or similar

#### Step 3: Test the Integration
```python
# Test your webhook with this Python script:
import requests

webhook_url = "YOUR_ZAPIER_WEBHOOK_URL"
test_data = {
    "text": "🔔 Test message from Reddit Prospects Dashboard",
    "total_prospects": 1,
    "high_priority_count": 1,
    "timestamp": "2024-01-01 12:00:00 UTC"
}

response = requests.post(webhook_url, json=test_data)
print(f"Status: {response.status_code}")
```

## 📊 How It Works

### 1. Content Discovery
The system searches Reddit using multiple strategies:

**Search Queries**:
- "customers only buy once"
- "repeat customers struggling"  
- "customer retention help"
- "one-time buyers problem"
- "customers don't come back"

**Target Subreddits**:
- r/entrepreneur
- r/ecommerce
- r/shopify
- r/smallbusiness
- r/businessowners
- r/dropship
- r/FulfillmentByAmazon
- r/startups
- r/marketing
- r/business

### 2. AI Analysis Pipeline

#### Pre-Filtering
- **Length Check**: Minimum 20 characters
- **Red Flag Detection**: Filters obvious spam and solution sellers
- **Pain Point Matching**: Must contain relevant keywords
- **Business Context**: Looks for business-related terms

#### AI Analysis (NVIDIA NIM)
The system sends each post to NVIDIA's Llama 3.1 model with this specialized prompt:

```
You are a lead qualification expert for customer retention marketing services.

Analyze this Reddit post to identify if this is a needy BUSINESS OWNER with customer retention problems (not someone selling solutions or sharing tips):

ONLY mark as highly relevant (score > 0.7) if the person is:
1. A business owner expressing NEED about customers not coming back
2. Asking for HELP with repeat purchases or customer retention 
3. Complaining about low customer lifetime value or one-time buyers
4. Sounds genuinely STUCK or WORRIED about their business metrics

Look for emotional language like: "struggling", "frustrated", "not working", "terrible results", "desperate", "stuck", "worried", "failing"
```

### 3. Scoring System

**Relevance Score (0.0 - 1.0)**:
- **0.9-1.0**: Highly frustrated business owner, immediate opportunity
- **0.7-0.8**: Good prospect with clear retention problems
- **0.5-0.6**: Potential prospect, needs more qualification
- **0.3-0.4**: Low relevance, general business discussion
- **0.0-0.2**: Irrelevant, spam, or solution seller

### 4. Intent Classification
- **frustrated_owner**: Perfect prospect expressing genuine problems
- **asking_for_help**: Business owner seeking assistance
- **solution_seller**: Person promoting services (filtered out)
- **spam**: Promotional content (filtered out)

## 🎛 Using the Dashboard

### Starting the Application
```bash
python app.py
```

Then open your browser to `http://localhost:8000`

### Main Interface

#### 1. Find New Prospects
- Click "Find New Prospects" button
- System searches Reddit and analyzes content
- Results appear in real-time sorted by relevance score

#### 2. Review Prospects
- **Content Column**: Shows post title and preview
- **Hover for Full Content**: Tooltip displays complete post text
- **Suggested Comment**: AI-generated engagement suggestion
- **Relevance Score**: Color-coded percentage (green = high, yellow = medium, red = low)
- **Community & Author**: Source information

#### 3. Bulk Actions
- **Select Individual**: Check boxes next to prospects
- **Select All**: Use header checkbox for bulk selection
- **Selected Counter**: Shows number of selected prospects

#### 4. Engagement
- **Direct Commenting**: Click "Comment" to edit and post responses
- **Send Reminder**: Send selected prospects to Slack for follow-up

#### 5. Export Data
- **Download CSV**: Export all results with complete analysis data

### CSV Export Fields

The exported CSV includes:
- `platform`: Always "reddit"
- `community`: Subreddit name
- `post_id`: Unique Reddit post identifier
- `author`: Reddit username
- `title`: Post title
- `content`: Full post content
- `nvidia_relevance_score`: AI relevance score (0.0-1.0)
- `is_relevant`: Boolean relevance flag
- `intent`: Classified intent type
- `sentiment_label`: Sentiment analysis result
- `sentiment_score`: Sentiment confidence
- `link`: Direct Reddit URL
- `timestamp`: When post was created
- `upvotes`: Reddit score
- `comments`: Number of comments
- `engagement_suggestion`: AI-generated comment suggestion
- `filter_reason`: Why post was filtered (if applicable)

## ⚙️ Configuration Options

### Pain Point Keywords
The system looks for these specific customer retention problems:

```python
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
```

### Question Patterns
Detects these help-seeking patterns:

```python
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
```

### Red Flag Filters
Automatically excludes these spam indicators:

```python
RED_FLAG_PHRASES = [
    "i help", "i offer", "check out my", "book a call", "dm me", "pm me",
    "my service", "my tool", "my agency", "we help", "our solution",
    "link in bio", "visit our", "try our", "use our", "hire me",
    "freelance", "remote job", "hiring", "looking to hire",
    "ai tool", "chatbot", "automation tool", "saas", "software solution",
    "course", "ebook", "masterclass", "webinar", "free download"
]
```

## 🔧 Advanced Configuration

### Rate Limiting
The system includes sophisticated rate limiting:

```python
# NVIDIA NIM API Limits
NVIDIA_MIN_INTERVAL = 1.0  # seconds between requests
NVIDIA_MAX_PER_MINUTE = 60  # requests per minute

# HuggingFace Limits  
HF_MIN_INTERVAL = 1.0  # seconds between requests
```

### Relevance Thresholds
Adjust these in the code to change filtering sensitivity:

```python
# In pre_filter_content()
should_analyze = total_score >= 2.0  # Lower = more permissive

# In crawl_reddit_enhanced()  
if (relevance_score >= 0.6 or is_relevant):  # Minimum relevance threshold
```

### Search Limits
Control how many posts to analyze:

```python
RESULT_LIMIT = int(os.getenv("RESULT_LIMIT", "30"))  # Set in .env file
reddit_limit = 10  # In crawl functions
```

## 🚨 Troubleshooting

### Common Issues

#### "Reddit client not initialized"
- Check your `.env` file has `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`
- Verify the credentials are correct
- Make sure the Reddit app type is "script"

#### "Invalid NVIDIA API key"
- Verify your API key format: `nvapi-xxxxxxxxx`
- Check you have access to Meta Llama 3.1 8B Instruct model
- Ensure you haven't exceeded free tier limits

#### "Permission denied" when commenting
- Add `REDDIT_USERNAME` and `REDDIT_PASSWORD` to `.env`
- Verify Reddit account credentials
- Check if the post is archived or locked

#### Zapier webhook not working
- Test the webhook URL directly with curl or Python
- Check Zapier Zap is turned ON
- Verify webhook URL format is correct

#### Low quality results
- Lower the relevance threshold in code
- Add more pain point keywords
- Adjust target subreddits list

### Debug Mode
Enable detailed logging by modifying the code:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Testing Components

#### Test Reddit Connection
```bash
python test_reddit_auth.py
```

#### Test Webhook Integration  
```bash
python test_webhook.py
```

#### Test Keywords
Visit `http://localhost:8000/test-keywords` to see active filters

## 📈 Performance & Limits

### API Rate Limits
- **NVIDIA NIM**: 60 requests/minute (free tier)
- **Reddit API**: ~60 requests/minute
- **HuggingFace**: Varies by model

### Expected Results
- **Processing Speed**: ~2-3 seconds per prospect
- **Quality Prospects**: 2-5 per search run
- **False Positive Rate**: <10% with AI analysis
- **Coverage**: Searches ~100-200 posts per run

### Scaling Considerations
- Run searches every 2-4 hours for fresh content
- Monitor API usage to avoid rate limits  
- Consider upgrading to paid NVIDIA NIM for higher throughput
- Use multiple Reddit accounts for higher limits

## 🤝 Contributing

This is a specialized tool for customer retention lead generation. Key areas for enhancement:

1. **Additional Platforms**: Extend to Twitter, LinkedIn, Facebook groups
2. **Advanced AI Models**: Integrate GPT-4, Claude, or other LLMs
3. **CRM Integration**: Connect to HubSpot, Salesforce, etc.
4. **Email Automation**: Direct email outreach capabilities
5. **Advanced Analytics**: Conversion tracking and ROI metrics

## 📄 License

This project is for business use in lead generation and customer acquisition. Please respect Reddit's Terms of Service and API guidelines when using this tool.

## 🔒 Security & Privacy

- **API Keys**: Never commit `.env` file to version control
- **Rate Limiting**: Respects all platform rate limits
- **Data Storage**: Minimal local storage, exports to CSV
- **Reddit ToS**: Follows Reddit's automation guidelines
- **Privacy**: Only analyzes public posts, no private data collection

## 📞 Support

For issues or questions:
1. Check the troubleshooting section above
2. Review the configuration options
3. Test individual components (Reddit, NVIDIA, Zapier)
4. Verify all API credentials are correct

Remember: This tool is designed to find genuine business prospects who need help with customer retention. Always engage authentically and provide real value when reaching out to prospects.
