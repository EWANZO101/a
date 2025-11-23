# IP addresses allowed to access admin panel
WHITELISTED_IPS = [
    '127.0.0.1',        # localhost
    '::1',              # localhost IPv6
    '92.25.173.186',    # Your IP address
    # Add more IPs as needed
]

# SnailyCAD Configuration
SNAILYCAD_PATH = '/home/snaily-cadv4'
SNAILYCAD_ENV_FILE = '/home/snaily-cadv4/.env'

# Web server settings
WEB_SERVER = 'cloudflare'  # Options: 'nginx' or 'cloudflare'
POSTGRES_VERSION = '16.9'  # Adjust to match your PostgreSQL version

