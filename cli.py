import sys
from ec2_agent import parse_request, launch_instance
import json


def main() -> None:
	if len(sys.argv) < 2:
		print("Usage: python cli.py \"Launch a t3.micro EC2 with Ubuntu 22.04...\"")
		sys.exit(1)
	prompt = " ".join(sys.argv[1:]).strip()
	spec = parse_request(prompt)
	print("\n\U0001F50E Parsed Spec:", json.dumps(spec, indent=2))
	instance = launch_instance(spec)
	print(f"\n\u2705 Launched: {instance['InstanceId']} | State: {instance['State']['Name']}")


if __name__ == "__main__":
	main()
