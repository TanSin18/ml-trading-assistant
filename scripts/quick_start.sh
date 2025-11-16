#!/bin/bash

# ML Trading Assistant - Quick Start Setup Script
# This script sets up the entire system in one command

set -e  # Exit on error

echo "=================================================="
echo "  ML Trading Assistant - Quick Start Setup"
echo "=================================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Step 1: Check Python version
echo "Step 1/8: Checking Python version..."
python_version=$(python3 --version 2>&1 | grep -oP '\d+\.\d+')
required_version="3.9"

if (( $(echo "$python_version >= $required_version" | bc -l) )); then
    echo -e "${GREEN}✓ Python $python_version detected${NC}"
else
    echo -e "${RED}✗ Python $required_version or higher required${NC}"
    echo "Current version: $python_version"
    exit 1
fi

# Step 2: Create virtual environment
echo ""
echo "Step 2/8: Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${YELLOW}⚠ Virtual environment already exists${NC}"
fi

# Step 3: Activate virtual environment
echo ""
echo "Step 3/8: Activating virtual environment..."
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"

# Step 4: Upgrade pip
echo ""
echo "Step 4/8: Upgrading pip..."
pip install --upgrade pip --quiet
echo -e "${GREEN}✓ Pip upgraded${NC}"

# Step 5: Install dependencies
echo ""
echo "Step 5/8: Installing dependencies..."
echo "(This may take a few minutes...)"
pip install -r requirements.txt --quiet
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Step 6: Create directories
echo ""
echo "Step 6/8: Creating directories..."
mkdir -p data models logs docs config
echo -e "${GREEN}✓ Directories created${NC}"

# Step 7: Set up .env file
echo ""
echo "Step 7/8: Setting up environment variables..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}⚠ .env file created from template${NC}"
    echo -e "${YELLOW}  → Edit .env and add your ANTHROPIC_API_KEY${NC}"
else
    echo -e "${YELLOW}⚠ .env file already exists (not overwriting)${NC}"
fi

# Step 8: Run tests
echo ""
echo "Step 8/8: Running system tests..."
python main.py test

echo ""
echo "=================================================="
echo -e "${GREEN}✓ Setup Complete!${NC}"
echo "=================================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Edit .env file and add your API keys:"
echo "   - ANTHROPIC_API_KEY (required)"
echo "   - TELEGRAM_BOT_TOKEN (optional, for notifications)"
echo "   - TELEGRAM_CHAT_ID (optional)"
echo ""
echo "2. Run your first morning briefing:"
echo "   python main.py morning"
echo ""
echo "3. Launch the dashboard:"
echo "   python main.py dashboard"
echo ""
echo "4. Read the docs:"
echo "   - README.md (start here)"
echo "   - docs/TRADE_PLAYBOOK.md (strategy guide)"
echo ""
echo "Happy trading! 📈"
echo ""
