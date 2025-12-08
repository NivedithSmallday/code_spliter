#!/bin/bash

echo "🔧 PR Splitter Setup"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Step 1: Check ngrok
echo -e "${YELLOW}Step 1: Checking ngrok installation...${NC}"
if command -v ngrok &> /dev/null; then
    echo -e "${GREEN}✅ ngrok is installed${NC}"
    ngrok version
else
    echo -e "${RED}❌ ngrok not found${NC}"
    echo -e "${YELLOW}Install ngrok:${NC}"
    echo "  Mac:   brew install ngrok"
    echo "  Linux: sudo apt install ngrok"
    echo "  Or download: https://ngrok.com/download"
    exit 1
fi

echo ""

# Step 2: Check Python
echo -e "${YELLOW}Step 2: Checking Python...${NC}"
if command -v python3 &> /dev/null; then
    echo -e "${GREEN}✅ Python 3 found${NC}"
    python3 --version
else
    echo -e "${RED}❌ Python 3 not found${NC}"
    exit 1
fi

echo ""

# Step 3: Create venv
echo -e "${YELLOW}Step 3: Creating virtual environment...${NC}"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✅ Virtual environment created${NC}"
else
    echo -e "${GREEN}✅ Virtual environment already exists${NC}"
fi

source venv/bin/activate

echo ""

# Step 4: Install dependencies
echo -e "${YELLOW}Step 4: Installing dependencies...${NC}"
pip install -q -r requirements.txt 2>/dev/null
echo -e "${GREEN}✅ Dependencies installed${NC}"

echo ""

# Step 5: Setup .env
echo -e "${YELLOW}Step 5: Setting up .env file...${NC}"
if [ ! -f .env ]; then
    cp .env.sample .env
    echo -e "${GREEN}✅ .env created from template${NC}"
    echo -e "${YELLOW}⚠️  Please edit .env and add your GITHUB_TOKEN${NC}"
else
    echo -e "${GREEN}✅ .env already exists${NC}"
fi

echo ""

# Step 6: Setup ngrok.yml
echo -e "${YELLOW}Step 6: Setting up ngrok configuration...${NC}"
if [ ! -f ngrok.yml ]; then
    cat > ngrok.yml << 'EOF'
authtoken: YOUR_NGROK_AUTH_TOKEN
version: "2"
tunnels:
  pr-splitter:
    proto: http
    addr: 8000
EOF
    echo -e "${GREEN}✅ ngrok.yml created${NC}"
    echo -e "${YELLOW}⚠️  Update authtoken in ngrok.yml${NC}"
else
    echo -e "${GREEN}✅ ngrok.yml already exists${NC}"
fi

echo ""
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✅ Setup complete!${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}📝 NEXT STEPS:${NC}"
echo ""
echo -e "${YELLOW}1. Edit .env file:${NC}"
echo "   nano .env"
echo "   Add your GITHUB_TOKEN"
echo ""
echo -e "${YELLOW}2. Edit ngrok.yml file:${NC}"
echo "   nano ngrok.yml"
echo "   Replace YOUR_NGROK_AUTH_TOKEN with your actual token"
echo ""
echo -e "${YELLOW}3. Start the server:${NC}"
echo "   ./start-server.sh"
echo ""
echo -e "${YELLOW}4. Setup GitHub webhook:${NC}"
echo "   The webhook URL will be shown when the server starts"
echo ""
echo -e "${YELLOW}📚 Links:${NC}"
echo -e "  GitHub Token:  ${BLUE}https://github.com/settings/tokens${NC}"
echo -e "  ngrok Token:   ${BLUE}https://dashboard.ngrok.com/auth/your-authtoken${NC}"
echo -e "  ngrok Pricing: ${BLUE}https://ngrok.com/pricing${NC}"
echo ""
echo -e "${YELLOW}💡 Note:${NC}"
echo "  Free ngrok plan: Random subdomains (e.g., abc123.ngrok.io)"
echo "  No custom subdomains needed!"
echo ""