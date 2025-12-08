#!/bin/bash

echo "🚀 Starting PR Splitter with ngrok..."
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Check if .env exists
if [ ! -f .env ]; then
    echo -e "${RED}❌ .env file not found!${NC}"
    echo "Please create .env file:"
    echo "  cp .env.sample .env"
    exit 1
fi

# Check if Python venv exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Install requirements
echo -e "${YELLOW}Installing dependencies...${NC}"
pip install -q -r requirements.txt 2>/dev/null

# Check if ngrok is installed
if ! command -v ngrok &> /dev/null; then
    echo -e "${RED}❌ ngrok is not installed!${NC}"
    echo -e "${YELLOW}Install ngrok:${NC}"
    echo "  brew install ngrok  (on Mac)"
    echo "  Or download from: https://ngrok.com/download"
    exit 1
fi

# Check if ngrok.yml exists
if [ ! -f ngrok.yml ]; then
    echo -e "${RED}❌ ngrok.yml file not found!${NC}"
    echo -e "${YELLOW}Creating ngrok.yml...${NC}"
    cat > ngrok.yml << 'EOF'
authtoken: YOUR_NGROK_AUTH_TOKEN
version: "2"
tunnels:
  pr-splitter:
    proto: http
    addr: 8000
EOF
    echo -e "${YELLOW}Edit ngrok.yml and add your authtoken from:${NC}"
    echo -e "${BLUE}https://dashboard.ngrok.com/auth/your-authtoken${NC}"
    exit 1
fi

# Check if authtoken is set in ngrok.yml
if grep -q "YOUR_NGROK_AUTH_TOKEN" ngrok.yml; then
    echo -e "${RED}❌ ngrok.yml has placeholder authtoken!${NC}"
    echo -e "${YELLOW}Update ngrok.yml with your real authtoken from:${NC}"
    echo -e "${BLUE}https://dashboard.ngrok.com/auth/your-authtoken${NC}"
    exit 1
fi

# Kill any existing ngrok processes
echo -e "${YELLOW}Cleaning up any existing ngrok processes...${NC}"
pkill -f ngrok 2>/dev/null
sleep 1

# Start ngrok in background
echo -e "${YELLOW}Starting ngrok tunnel...${NC}"
ngrok start pr-splitter --config ngrok.yml > /tmp/ngrok.log 2>&1 &
NGROK_PID=$!

# Wait for ngrok to start
echo -e "${YELLOW}Waiting for ngrok to start...${NC}"
sleep 5

# Check if ngrok process is still running
if ! kill -0 $NGROK_PID 2>/dev/null; then
    echo -e "${RED}❌ ngrok process exited unexpectedly!${NC}"
    echo -e "${YELLOW}Check ngrok logs:${NC}"
    cat /tmp/ngrok.log
    exit 1
fi

# Check if ngrok API is responding
if ! curl -s http://localhost:4040/api/tunnels > /dev/null 2>&1; then
    echo -e "${RED}❌ ngrok API not responding!${NC}"
    echo -e "${YELLOW}ngrok logs:${NC}"
    cat /tmp/ngrok.log
    kill $NGROK_PID 2>/dev/null
    exit 1
fi

# Get ngrok URL with retry
NGROK_URL=""
for i in {1..10}; do
    NGROK_URL=$(curl -s http://localhost:4040/api/tunnels 2>/dev/null | python3 -c "import sys, json; data = json.load(sys.stdin); tunnels = data.get('tunnels', []); print(tunnels[0]['public_url'] if tunnels else '')" 2>/dev/null)
    if [ ! -z "$NGROK_URL" ]; then
        break
    fi
    echo -e "${YELLOW}Waiting for ngrok URL... ($i/10)${NC}"
    sleep 1
done

if [ -z "$NGROK_URL" ]; then
    echo -e "${RED}❌ Failed to get ngrok URL!${NC}"
    echo -e "${YELLOW}ngrok logs:${NC}"
    cat /tmp/ngrok.log
    kill $NGROK_PID 2>/dev/null
    exit 1
fi

# Save URL to file for reference
echo "$NGROK_URL" > /tmp/ngrok_url.txt

echo -e "${GREEN}✅ ngrok tunnel started!${NC}"
echo -e "${GREEN}Public URL: ${NGROK_URL}${NC}"
echo ""
echo -e "${YELLOW}📋 GitHub webhook should point to:${NC}"
echo -e "${GREEN}${NGROK_URL}/webhooks/github${NC}"
echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${YELLOW}🚀 Server Details:${NC}"
echo -e "  Local Port:   http://localhost:8000"
echo -e "  Public URL:   ${NGROK_URL}"
echo -e "  Webhook URL:  ${NGROK_URL}/webhooks/github"
echo -e "  ngrok Process: $NGROK_PID"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}⚠️  IMPORTANT:${NC}"
echo "  1. Copy the Webhook URL above"
echo "  2. Go to GitHub repo → Settings → Webhooks"
echo "  3. Add webhook with the URL above"
echo "  4. Keep this terminal running!"
echo ""

# Start PR Splitter server
echo -e "${YELLOW}Starting PR Splitter server on port 8000...${NC}"
echo ""

# Cleanup on exit
trap "
  echo ''
  echo -e '${YELLOW}Shutting down...${NC}'
  kill $NGROK_PID 2>/dev/null
  echo -e '${RED}Server stopped.${NC}'
" EXIT

python main.py