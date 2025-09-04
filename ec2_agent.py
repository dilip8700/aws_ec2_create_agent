import os
import sys
import json
import re
from typing import Dict, Any

import boto3

try:
	import google.generativeai as genai
except ImportError as exc:
	raise SystemExit("google-generativeai is not installed. Run: pip install -r requirements.txt") from exc

try:
	from dotenv import load_dotenv
except ImportError:
	# Optional: we only use dotenv if present
	def load_dotenv(*args, **kwargs):
		return False


# Load environment variables from .env if present
load_dotenv()

# --- Gemini setup ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
	raise SystemExit("GEMINI_API_KEY is not set. Set it in your environment or .env file.")

genai.configure(api_key=GEMINI_API_KEY)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# --- AWS setup ---
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
ec2 = boto3.client("ec2", region_name=AWS_REGION)
ssm = boto3.client("ssm", region_name=AWS_REGION)


def parse_request(user_prompt: str) -> Dict[str, Any]:
	"""Use Gemini to turn a human request into structured JSON for EC2.

	Expected keys:
	{
	  "Image": "Ubuntu 22.04 or AMI ID",
	  "InstanceType": "t3.micro, m5.large etc",
	  "VolumeSize": 20,
	  "KeyName": "AWS keypair name",
	  "SecurityGroupIds": ["sg-xxxx"],
	  "Name": "instance name"
	}
	"""
	instruction = f"""
	Convert the following request into JSON for AWS EC2. Output only valid JSON with keys:
	{{
	  "Image": "Ubuntu 22.04 or AMI ID",
	  "InstanceType": "t3.micro, m5.large etc",
	  "VolumeSize": 20,
	  "KeyName": "AWS keypair name",
	  "SecurityGroupIds": ["sg-xxxx"],
	  "Name": "instance name"
	}}
	Request: {user_prompt}
	"""
	response = genai.GenerativeModel(GEMINI_MODEL).generate_content(instruction)
	text = (response.text or "").strip()

	# Try to extract first JSON object
	match = re.search(r"\{[\s\S]*\}", text)
	if match:
		json_str = match.group(0)
		try:
			return json.loads(json_str)
		except json.JSONDecodeError:
			pass

	# Fallback: empty spec
	return {}


def resolve_ami(image: str) -> str:
	"""Resolve an AMI ID when user specifies a name like 'Ubuntu 22.04'."""
	if not image:
		image = "Ubuntu 22.04"
	if image.lower().startswith("ami-"):
		return image

	# Canonical Ubuntu 22.04 AMD64 HVM EBS parameter (gp2 path is still maintained by AWS)
	param_name = "/aws/service/canonical/ubuntu/server/22.04/stable/current/amd64/hvm/ebs-gp2/ami-id"
	try:
		param = ssm.get_parameter(Name=param_name)
		return param["Parameter"]["Value"]
	except ssm.exceptions.ParameterNotFound as exc:
		raise SystemExit(f"SSM Parameter not found: {param_name}. Ensure ssm:GetParameter permission.") from exc


def _looks_like_sg_id(value: str) -> bool:
	return isinstance(value, str) and re.fullmatch(r"sg-[0-9a-fA-F]+", value or "") is not None


def launch_instance(spec: Dict[str, Any]) -> Dict[str, Any]:
	"""Launch a single EC2 instance based on the parsed spec."""
	ami = resolve_ami(spec.get("Image", "Ubuntu 22.04"))
	params: Dict[str, Any] = {
		"ImageId": ami,
		"InstanceType": spec.get("InstanceType", "t3.micro"),
		"MinCount": 1,
		"MaxCount": 1,
	}

	# Key pair: only include if looks non-placeholder
	key_name = str(spec.get("KeyName", "")).strip()
	if key_name and "your-key" not in key_name.lower() and "keypair" not in key_name.lower():
		# Only include if the key exists in this region
		try:
			ec2.describe_key_pairs(KeyNames=[key_name])
			params["KeyName"] = key_name
		except Exception:
			print(f"Skipping KeyName '{key_name}': key pair not found in {AWS_REGION}.")

	# Security groups: include only valid sg- IDs; otherwise omit to use default
	sg_ids = spec.get("SecurityGroupIds")
	if isinstance(sg_ids, list):
		clean = []
		for sg in sg_ids:
			candidate = str(sg).strip()
			if _looks_like_sg_id(candidate) and candidate.lower() not in {"sg-0123456789abcdef0", "sg-xxxx"}:
				clean.append(candidate)
		if clean:
			params["SecurityGroupIds"] = clean
	if spec.get("VolumeSize"):
		params["BlockDeviceMappings"] = [{
			"DeviceName": "/dev/xvda",
			"Ebs": {
				"VolumeSize": int(spec["VolumeSize"]),
				"VolumeType": "gp3",
			}
		}]

	resp = ec2.run_instances(**params)
	instance = resp["Instances"][0]

	name_tag = spec.get("Name")
	if name_tag:
		ec2.create_tags(Resources=[instance["InstanceId"]], Tags=[{"Key": "Name", "Value": name_tag}])

	return instance


def main() -> None:
	if len(sys.argv) > 1:
		user_input = " ".join(sys.argv[1:]).strip()
	else:
		user_input = input("Enter your request: ").strip()

	if not user_input:
		raise SystemExit("No request provided.")

	spec = parse_request(user_input)
	print("\n\U0001F50E Parsed Spec:", json.dumps(spec, indent=2))

	instance = launch_instance(spec)
	print(f"\n\u2705 Launched: {instance['InstanceId']} | State: {instance['State']['Name']}")


if __name__ == "__main__":
	main()
