## Gemini + AWS EC2 Agent (AWS-only runtime)

This project runs on AWS (using your IAM user credentials) and uses Google Gemini (AI Studio API key) to translate natural language into a structured EC2 spec, then launches EC2 via boto3.

### Prerequisites
- Python 3.9+
- AWS IAM user with permissions:
  - ec2:RunInstances, ec2:DescribeInstances, ec2:StartInstances, ec2:StopInstances, ec2:TerminateInstances, ec2:ModifyInstanceAttribute, ec2:CreateTags
  - ssm:GetParameter
- Google AI Studio key (no GCP/Vertex setup needed)

### 1) Get Gemini API Key (Google AI Studio)
- Open AI Studio → Get API Key → copy it.
- Set it as an environment variable:

PowerShell (current session):
```powershell
$env:GEMINI_API_KEY="your_api_key_here"
```
CMD (persist for future shells):
```cmd
setx GEMINI_API_KEY "your_api_key_here"
```
macOS/Linux (bash/zsh):
```bash
export GEMINI_API_KEY="your_api_key_here"
```

You can also copy `.env.example` to `.env` and fill values.

### 2) Configure AWS Credentials
Use AWS CLI:
```powershell
aws configure
```
Or set env vars (PowerShell):
```powershell
$env:AWS_ACCESS_KEY_ID="your_key"
$env:AWS_SECRET_ACCESS_KEY="your_secret"
$env:AWS_DEFAULT_REGION="us-east-1"
```
CMD:
```cmd
setx AWS_ACCESS_KEY_ID "your_key"
setx AWS_SECRET_ACCESS_KEY "your_secret"
setx AWS_DEFAULT_REGION "us-east-1"
```
macOS/Linux:
```bash
export AWS_ACCESS_KEY_ID="your_key"
export AWS_SECRET_ACCESS_KEY="your_secret"
export AWS_DEFAULT_REGION="us-east-1"
```

### 3) Install Dependencies
```bash
pip install -r requirements.txt
```

### 4) Run the Agent
Interactive mode:
```bash
python ec2_agent.py
```
Example prompt:
```
Launch a t3.micro EC2 with Ubuntu 22.04, 30GB disk, Name=demo-server, key=my-key, sg-0a12345
```

CLI one-liner:
```bash
python cli.py "Launch a t3.micro EC2 with Ubuntu 22.04, 30GB disk, Name=demo-server, key=my-key, sg-0a12345"
```

### Notes
- Default region is `us-east-1` unless you set `AWS_DEFAULT_REGION`.
- AMI resolution uses SSM public parameter for Ubuntu 22.04. Ensure the IAM user has `ssm:GetParameter`.
- Security groups (`SecurityGroupIds`) and a valid key pair (`KeyName`) must already exist in your account/region.
- The code uses the `gemini-1.5-flash` model by default. Override with `GEMINI_MODEL` if needed.
