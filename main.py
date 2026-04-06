import os
import subprocess
import sys

def run_daphne():
    """
    Runs the Daphne ASGI server for the delivery_app project.
    """
    # The ASGI application location
    asgi_app = "delivery_app.asgi:application"
    
    # Default host and port
    host = "0.0.0.0"
    port = "8000"
    
    # Check if port is provided in arguments
    if len(sys.argv) > 1:
        port = sys.argv[1]
        
    # Construct the Daphne command
    # Using 'python -m daphne' to ensure the correct environment is used
    command = [
        "daphne",
        "-b", host,
        "-p", port,
        asgi_app
    ]
    
    print(f"Starting Daphne server on {host}:{port}...")
    print(f"Running command: {' '.join(command)}")
    
    try:
        # Check if daphne is installed
        subprocess.run(["daphne", "-v"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Error: Daphne is not installed or not in the PATH.")
        print("Please install it using: pip install daphne")
        sys.exit(1)

    try:
        # Execute Daphne
        subprocess.run(command, check=True)
    except KeyboardInterrupt:
        print("\nStopping Daphne server...")
    except subprocess.CalledProcessError as e:
        print(f"Error: Daphne server exited with error code {e.returncode}")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    run_daphne()
