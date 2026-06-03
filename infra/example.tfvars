# Copy to terraform.tfvars and adjust. All optional — defaults give a working
# demo-runtime deployment with no API keys.

region    = "us-east-1"
project   = "yuno"
image_tag = "v1"

# Real agent execution (needs an image built with --build-arg WITH_OPENCLAW=1):
# runtime           = "openclaw"
# anthropic_api_key = "sk-ant-..."

# Live Slack channel (Socket Mode — no public webhook needed):
# slack_bot_token = "xoxb-..."
# slack_app_token = "xapp-..."
