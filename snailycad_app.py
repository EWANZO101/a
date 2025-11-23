from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import os
import subprocess
import shutil
from datetime import datetime
import re
from snailycad_config import WHITELISTED_IPS

app = Flask(__name__)
app.secret_key = 'snailycad-secret-key-change-this-in-production'

ENV_FILE_PATH = '/home/snaily-cadv4/.env'

def check_ip():
    """Check if the request IP is whitelisted"""
    client_ip = request.environ.get('HTTP_X_REAL_IP', request.remote_addr)
    if client_ip not in WHITELISTED_IPS:
        return False
    return True

@app.before_request
def before_request():
    """Check IP whitelist before each request"""
    if not check_ip():
        return redirect('https://snailycad.org/')

def parse_env_file(file_path):
    """Parse .env file into key-value pairs"""
    env_vars = {}
    if os.path.exists(file_path):
        with open(file_path, 'r') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        env_vars[key.strip()] = value.strip()
    return env_vars

def write_env_file(file_path, env_vars):
    """Write environment variables back to .env file"""
    # Create backup
    if os.path.exists(file_path):
        backup_path = f"{file_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        shutil.copy2(file_path, backup_path)
    
    with open(file_path, 'w') as f:
        for key, value in env_vars.items():
            f.write(f"{key}={value}\n")

# ============================================================================
# PAGE 1: ENVIRONMENT EDITOR (/)
# ============================================================================

@app.route('/')
def editor():
    """Main .env editor page with live and form editing"""
    env_vars = parse_env_file(ENV_FILE_PATH)
    return render_template('snailycad_editor.html', env_vars=env_vars)

@app.route('/save-env', methods=['POST'])
def save_env():
    """Save .env file changes (form-based)"""
    try:
        env_vars = {}
        form_data = request.form.to_dict()
        
        # Process form data
        for key, value in form_data.items():
            if key.startswith('key_'):
                index = key.split('_')[1]
                var_key = form_data.get(f'key_{index}', '').strip()
                var_value = form_data.get(f'value_{index}', '').strip()
                if var_key:  # Only add if key is not empty
                    env_vars[var_key] = var_value
        
        write_env_file(ENV_FILE_PATH, env_vars)
        flash('SnailyCAD environment file saved successfully!', 'success')
    except Exception as e:
        flash(f'Error saving file: {str(e)}', 'error')
    
    return redirect(url_for('editor'))

@app.route('/save-env-live', methods=['POST'])
def save_env_live():
    """Save .env file changes (live editor)"""
    try:
        content = request.form.get('content', '')
        
        # Create backup
        if os.path.exists(ENV_FILE_PATH):
            backup_path = f"{ENV_FILE_PATH}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(ENV_FILE_PATH, backup_path)
        
        # Write new content
        with open(ENV_FILE_PATH, 'w') as f:
            f.write(content)
        
        return jsonify({'success': True, 'message': 'Environment file saved successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/get-env-content')
def get_env_content():
    """Get current .env file content for live editor"""
    try:
        if os.path.exists(ENV_FILE_PATH):
            with open(ENV_FILE_PATH, 'r') as f:
                content = f.read()
        else:
            content = "# SnailyCAD Environment Configuration\n# Add your environment variables below\n\n"
        
        return jsonify({'success': True, 'content': content})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/auto-save-env', methods=['POST'])
def auto_save_env():
    """Auto-save .env file changes"""
    try:
        content = request.form.get('content', '')
        
        # Write without creating backup (for auto-save)
        with open(ENV_FILE_PATH, 'w') as f:
            f.write(content)
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# ============================================================================
# PAGE 2: DISCORD MANAGEMENT (/discord)
# ============================================================================

@app.route('/discord')
def discord_management():
    """Discord management page"""
    return render_template('discord_management.html')

@app.route('/disable-discord-auth', methods=['POST'])
def disable_discord_auth():
    """Disable Discord authentication using PostgreSQL"""
    try:
        # Create the PostgreSQL command
        psql_command = '''
        sudo -i -u postgres psql snaily-cad-v4 << 'EOF'
-- Disable FORCE_DISCORD_AUTH
UPDATE public."CadFeature" SET "isEnabled" = false WHERE feature = 'FORCE_DISCORD_AUTH';
-- Confirm the change
SELECT feature, "isEnabled" FROM public."CadFeature" WHERE feature = 'FORCE_DISCORD_AUTH';
EOF
        '''
        
        # Execute the command
        result = subprocess.run(psql_command, shell=True, capture_output=True, text=True, timeout=30)
        
        output_lines = [
            "✅ Disabling FORCE_DISCORD_AUTH in SnailyCAD database...",
            "",
            "PostgreSQL Output:",
            result.stdout,
        ]
        
        if result.stderr and "ERROR" in result.stderr:
            output_lines.append("Errors:")
            output_lines.append(result.stderr)
            
        if result.returncode == 0:
            output_lines.append("✅ FORCE_DISCORD_AUTH has been disabled successfully!")
            return jsonify({
                'success': True,
                'output': '\n'.join(output_lines)
            })
        else:
            return jsonify({
                'success': False,
                'error': f'PostgreSQL command failed: {result.stderr}'
            })
            
    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Database command timed out'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/unlink-discord', methods=['POST'])
def unlink_discord():
    """Unlink Discord ID from user account using PostgreSQL"""
    try:
        discord_id = request.form.get('discord_id', '').strip()
        db_password = request.form.get('db_password', '').strip()
        
        if not discord_id:
            return jsonify({'success': False, 'error': 'Discord ID is required'})
            
        if not db_password:
            return jsonify({'success': False, 'error': 'Database password is required'})
        
        # Create the PostgreSQL command with password
        psql_command = f'''
        PGPASSWORD="{db_password}" psql -U postgres -d snaily-cad-v4 -h localhost << 'EOF'
-- Step 1: Show the user with this Discord ID
SELECT id, username, "discordId" FROM public."User" WHERE "discordId" = '{discord_id}';
-- Step 2: Unlink the Discord ID  
UPDATE public."User" SET "discordId" = NULL WHERE "discordId" = '{discord_id}';
-- Step 3: Confirm the unlink
SELECT 'Users with NULL discordId:' as info;
SELECT id, username FROM public."User" WHERE "discordId" IS NULL AND username IS NOT NULL LIMIT 5;
EOF
        '''
        
        # Execute the command
        result = subprocess.run(psql_command, shell=True, capture_output=True, text=True, timeout=30)
        
        output_lines = [
            f"🔍 Unlinking Discord ID: {discord_id}",
            "",
            "PostgreSQL Output:",
            result.stdout,
        ]
        
        if result.stderr and "ERROR" in result.stderr:
            output_lines.append("Errors:")
            output_lines.append(result.stderr)
            
        if result.returncode == 0:
            output_lines.append("✅ Done. If the Discord ID existed, it has been unlinked.")
            return jsonify({
                'success': True,
                'output': '\n'.join(output_lines)
            })
        else:
            return jsonify({
                'success': False,
                'error': f'PostgreSQL command failed. Check your password and database connection.'
            })
            
    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Database command timed out'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

# ============================================================================
# PAGE 3: NGINX CONFIGURATION (/nginx-config)
# ============================================================================

@app.route('/nginx-config')
def nginx_config():
    """Nginx configuration editor"""
    nginx_file_path = '/etc/nginx/sites-available/snailycad.conf'
    config_content = ""
    
    try:
        if os.path.exists(nginx_file_path):
            with open(nginx_file_path, 'r') as f:
                config_content = f.read()
        else:
            # Provide default nginx config if file doesn't exist
            config_content = """server {
    listen 80;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }
}"""
    except Exception as e:
        flash(f'Error reading nginx config: {str(e)}', 'error')
    
    return render_template('nginx_editor.html', config_content=config_content)

@app.route('/save-nginx-config', methods=['POST'])
def save_nginx_config():
    """Save nginx configuration"""
    try:
        nginx_file_path = '/etc/nginx/sites-available/snailycad.conf'
        config_content = request.form.get('config_content', '')
        
        if not config_content.strip():
            return jsonify({'success': False, 'error': 'Configuration cannot be empty'})
        
        # Create backup
        if os.path.exists(nginx_file_path):
            backup_path = f"{nginx_file_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(nginx_file_path, backup_path)
        
        # Write new config
        with open(nginx_file_path, 'w') as f:
            f.write(config_content)
        
        return jsonify({'success': True, 'message': 'Nginx configuration saved successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/test-nginx-config', methods=['POST'])
def test_nginx_config():
    """Test nginx configuration"""
    try:
        result = subprocess.run(['sudo', 'nginx', '-t'], 
                              capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            return jsonify({
                'success': True,
                'output': result.stdout + result.stderr,
                'message': 'Nginx configuration is valid!'
            })
        else:
            return jsonify({
                'success': False,
                'output': result.stdout + result.stderr,
                'error': 'Nginx configuration has errors!'
            })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/reload-nginx', methods=['POST'])
def reload_nginx():
    """Reload nginx configuration"""
    try:
        # Test config first
        test_result = subprocess.run(['sudo', 'nginx', '-t'], 
                                   capture_output=True, text=True, timeout=30)
        
        if test_result.returncode != 0:
            return jsonify({
                'success': False,
                'error': f'Config test failed: {test_result.stderr}'
            })
        
        # Reload nginx
        reload_result = subprocess.run(['sudo', 'systemctl', 'reload', 'nginx'], 
                                     capture_output=True, text=True, timeout=30)
        
        if reload_result.returncode == 0:
            return jsonify({
                'success': True,
                'output': 'Nginx configuration reloaded successfully!'
            })
        else:
            return jsonify({
                'success': False,
                'error': f'Failed to reload nginx: {reload_result.stderr}'
            })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# ============================================================================
# PAGE 4: CLOUDFLARE TUNNEL (/cloudflare-tunnel)
# ============================================================================

@app.route('/cloudflare-tunnel')
def cloudflare_tunnel():
    """Cloudflare tunnel management page"""
    return render_template('cloudflare_tunnel.html')

@app.route('/install-cloudflare-tunnel', methods=['POST'])
def install_cloudflare_tunnel():
    """Install Cloudflare Tunnel"""
    try:
        commands = [
            'wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb',
            'sudo dpkg -i cloudflared-linux-amd64.deb',
            'rm -f cloudflared-linux-amd64.deb',
            'cloudflared --version'
        ]
        
        output = []
        for cmd in commands:
            output.append(f"🔄 Executing: {cmd}")
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=120)
            
            if result.returncode == 0:
                output.append(f"✅ Success")
                if result.stdout:
                    output.append(f"Output: {result.stdout.strip()}")
            else:
                output.append(f"❌ Failed")
                if result.stderr:
                    output.append(f"Error: {result.stderr.strip()}")
            output.append("---")
        
        return jsonify({
            'success': True,
            'output': '\n'.join(output) + '\n\n🎉 Cloudflare Tunnel installed successfully!'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/setup-tunnel', methods=['POST'])
def setup_tunnel():
    """Setup Cloudflare tunnel"""
    try:
        tunnel_token = request.form.get('tunnel_token', '').strip()
        
        if not tunnel_token:
            return jsonify({'success': False, 'error': 'Tunnel token is required'})
        
        # Install tunnel as service
        install_cmd = f'sudo cloudflared service install {tunnel_token}'
        result = subprocess.run(install_cmd, shell=True, capture_output=True, text=True, timeout=60)
        
        if result.returncode != 0:
            return jsonify({
                'success': False,
                'error': f'Failed to install tunnel service: {result.stderr}'
            })
        
        # Enable and start service
        enable_result = subprocess.run(['sudo', 'systemctl', 'enable', 'cloudflared'], 
                                     capture_output=True, text=True)
        start_result = subprocess.run(['sudo', 'systemctl', 'start', 'cloudflared'], 
                                    capture_output=True, text=True)
        
        return jsonify({
            'success': True,
            'output': f'Cloudflare tunnel setup successfully!\nService enabled: {enable_result.returncode == 0}\nService started: {start_result.returncode == 0}'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

# ============================================================================
# PAGE 5: CONFIG EDITOR (/config-editor)
# ============================================================================

@app.route('/config-editor')
def config_editor():
    """Configuration file editor"""
    config_file_path = '/opt/snailycad-admin/snailycad_config.py'
    config_content = ""
    
    try:
        if os.path.exists(config_file_path):
            with open(config_file_path, 'r') as f:
                config_content = f.read()
    except Exception as e:
        flash(f'Error reading config file: {str(e)}', 'error')
    
    return render_template('config_editor.html', config_content=config_content)

@app.route('/save-config', methods=['POST'])
def save_config():
    """Save configuration file"""
    try:
        config_file_path = '/opt/snailycad-admin/snailycad_config.py'
        config_content = request.form.get('config_content', '')
        
        if not config_content.strip():
            return jsonify({'success': False, 'error': 'Configuration cannot be empty'})
        
        # Create backup
        if os.path.exists(config_file_path):
            backup_path = f"{config_file_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(config_file_path, backup_path)
        
        # Write new config
        with open(config_file_path, 'w') as f:
            f.write(config_content)
        
        return jsonify({'success': True, 'message': 'Configuration saved successfully! Restart the admin panel to apply changes.'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/test-config', methods=['POST'])
def test_config():
    """Test configuration syntax"""
    try:
        config_content = request.form.get('config_content', '')
        
        if not config_content.strip():
            return jsonify({'success': False, 'error': 'Configuration cannot be empty'})
        
        # Create temporary file to test syntax
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as temp_file:
            temp_file.write(config_content)
            temp_file_path = temp_file.name
        
        try:
            # Try to compile the Python code
            with open(temp_file_path, 'r') as f:
                compile(f.read(), temp_file_path, 'exec')
            
            # Try to import and check required variables
            import importlib.util
            spec = importlib.util.spec_from_file_location("test_config", temp_file_path)
            test_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(test_module)
            
            # Check for required variables
            required_vars = ['WHITELISTED_IPS']
            missing_vars = []
            for var in required_vars:
                if not hasattr(test_module, var):
                    missing_vars.append(var)
            
            if missing_vars:
                return jsonify({
                    'success': False,
                    'error': f'Missing required variables: {", ".join(missing_vars)}'
                })
            
            # Check WHITELISTED_IPS format
            if not isinstance(test_module.WHITELISTED_IPS, list):
                return jsonify({
                    'success': False,
                    'error': 'WHITELISTED_IPS must be a list'
                })
            
            return jsonify({
                'success': True,
                'message': 'Configuration syntax is valid!'
            })
            
        except SyntaxError as e:
            return jsonify({
                'success': False,
                'error': f'Syntax error: {str(e)}'
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Configuration error: {str(e)}'
            })
        finally:
            # Clean up temporary file
            os.unlink(temp_file_path)
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/restart-admin', methods=['POST'])
def restart_admin():
    """Restart the admin panel service"""
    try:
        # Try to restart the systemd service
        result = subprocess.run(['sudo', 'systemctl', 'restart', 'snailycad-admin'], 
                              capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            return jsonify({
                'success': True,
                'output': 'Admin panel service restart initiated. Please refresh the page in a few seconds.'
            })
        else:
            return jsonify({
                'success': False,
                'error': f'Failed to restart service: {result.stderr}'
            })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# ============================================================================
# PAGE 6: COMMANDS (/commands)
# ============================================================================

@app.route('/commands')
def commands():
    """Commands page for SnailyCAD management"""
    # Get list of system users for dropdown
    try:
        result = subprocess.run(['cut', '-d:', '-f1', '/etc/passwd'], 
                              capture_output=True, text=True)
        all_users = result.stdout.strip().split('\n')
        # Filter to only show users with home directories
        system_users = []
        for user in all_users:
            home_dir = f'/home/{user}'
            if os.path.exists(home_dir):
                system_users.append(user)
    except:
        system_users = []
    
    return render_template('snailycad_commands.html', system_users=system_users)

@app.route('/restart-snailycad', methods=['POST'])
def restart_snailycad():
    """Restart SnailyCAD services"""
    try:
        services_to_restart = [
            ('snailycad', 'SnailyCAD Application'),
            ('postgresql', 'PostgreSQL Database'),
            ('nginx', 'Nginx Web Server')
        ]
        
        output = []
        output.append("🔄 Restarting SnailyCAD services...")
        output.append("")
        
        for service_name, display_name in services_to_restart:
            try:
                output.append(f"🔄 Restarting {display_name}...")
                result = subprocess.run(['sudo', 'systemctl', 'restart', service_name], 
                                      capture_output=True, text=True, timeout=30)
                
                if result.returncode == 0:
                    output.append(f"✅ {display_name} restarted successfully")
                else:
                    output.append(f"⚠️ {display_name} restart failed: {result.stderr.strip()}")
                    
            except subprocess.TimeoutExpired:
                output.append(f"⏰ {display_name} restart timed out")
            except Exception as e:
                output.append(f"❌ {display_name} restart error: {str(e)}")
            
            output.append("---")
        
        output.append("🎉 Service restart process completed!")
        
        return jsonify({
            'success': True,
            'output': '\n'.join(output)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to restart services: {str(e)}'
        })

@app.route('/clear-cache', methods=['POST'])
def clear_cache():
    """Clear SnailyCAD cache and rebuild"""
    try:
        commands = [
            ('cd /home/snaily-cadv4 && npm run build', 'Building SnailyCAD'),
            ('cd /home/snaily-cadv4 && npx prisma generate', 'Generating Prisma client'),
            ('sudo systemctl restart snailycad', 'Restarting SnailyCAD service')
        ]
        
        output = []
        output.append("🔄 Starting SnailyCAD cache clear and rebuild process...")
        output.append("")
        
        for cmd, description in commands:
            output.append(f"🔄 {description}...")
            try:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=180)
                
                if result.returncode == 0:
                    output.append(f"✅ {description} completed successfully")
                    if result.stdout:
                        # Only show relevant output, not everything
                        stdout_lines = result.stdout.strip().split('\n')
                        if len(stdout_lines) > 10:
                            output.append(f"Output: ...{stdout_lines[-3:]}")
                        else:
                            output.append(f"Output: {result.stdout.strip()}")
                else:
                    output.append(f"❌ {description} failed")
                    if result.stderr:
                        output.append(f"Error: {result.stderr.strip()}")
                        
            except subprocess.TimeoutExpired:
                output.append(f"⏰ {description} timed out")
            except Exception as e:
                output.append(f"❌ {description} error: {str(e)}")
            
            output.append("---")
        
        output.append("🎉 SnailyCAD cache cleared and rebuilt successfully!")
        
        return jsonify({
            'success': True,
            'output': '\n'.join(output)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/update-permissions', methods=['POST'])
def update_permissions():
    """Fix SnailyCAD file permissions"""
    try:
        commands = [
            ('sudo chown -R snaily-cadv4:snaily-cadv4 /home/snaily-cadv4', 'Setting owner permissions'),
            ('sudo chmod -R 755 /home/snaily-cadv4', 'Setting directory permissions'),
            ('sudo chmod -R 777 /home/snaily-cadv4/.next', 'Setting .next permissions'),
            ('sudo chmod -R 777 /home/snaily-cadv4/node_modules', 'Setting node_modules permissions')
        ]
        
        output = []
        output.append("🔐 Fixing SnailyCAD file permissions...")
        output.append("")
        
        for cmd, description in commands:
            output.append(f"🔄 {description}...")
            try:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
                
                if result.returncode == 0:
                    output.append(f"✅ {description} completed")
                else:
                    output.append(f"⚠️ {description} warning: {result.stderr.strip()}")
                    
            except subprocess.TimeoutExpired:
                output.append(f"⏰ {description} timed out")
            except Exception as e:
                output.append(f"❌ {description} error: {str(e)}")
            
            output.append("---")
        
        output.append("🔒 SnailyCAD permissions updated successfully!")
        
        return jsonify({
            'success': True,
            'output': '\n'.join(output)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/create-user', methods=['POST'])
def create_user():
    """Create Ubuntu system user"""
    try:
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            return jsonify({'success': False, 'error': 'Username and password are required'})
        
        # Validate username
        if not re.match(r'^[a-z][a-z0-9_-]*$', username):
            return jsonify({'success': False, 'error': 'Invalid username format'})
        
        # Check if user already exists
        check_result = subprocess.run(['id', username], capture_output=True, text=True)
        if check_result.returncode == 0:
            return jsonify({'success': False, 'error': f'User {username} already exists'})
        
        # Create user
        create_result = subprocess.run(['sudo', 'useradd', '-m', '-s', '/bin/bash', username], 
                                     capture_output=True, text=True)
        
        if create_result.returncode != 0:
            return jsonify({'success': False, 'error': f'Failed to create user: {create_result.stderr}'})
        
        # Set password
        passwd_process = subprocess.Popen(['sudo', 'passwd', username], 
                                        stdin=subprocess.PIPE, 
                                        stdout=subprocess.PIPE, 
                                        stderr=subprocess.PIPE, 
                                        text=True)
        
        stdout, stderr = passwd_process.communicate(input=f'{password}\n{password}\n')
        
        if passwd_process.returncode != 0:
            # If password setting failed, remove the user
            subprocess.run(['sudo', 'userdel', '-r', username], capture_output=True)
            return jsonify({'success': False, 'error': f'Failed to set password: {stderr}'})
        
        return jsonify({
            'success': True,
            'output': f'✅ User {username} created successfully with home directory'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/delete-user', methods=['POST'])
def delete_user():
    """Delete Ubuntu system user"""
    try:
        username = request.form.get('username', '').strip()
        
        if not username:
            return jsonify({'success': False, 'error': 'Username is required'})
        
        # Safety check - don't delete system users
        system_users = ['root', 'daemon', 'bin', 'sys', 'sync', 'games', 'man', 'lp', 
                       'mail', 'news', 'uucp', 'proxy', 'www-data', 'backup', 'list', 
                       'nobody', 'systemd-timesync', 'systemd-network', 'systemd-resolve',
                       'postgres', 'snailycad', 'snaily-cadv4']
        
        if username in system_users:
            return jsonify({'success': False, 'error': 'Cannot delete system users'})
        
        # Check if user exists
        check_result = subprocess.run(['id', username], capture_output=True, text=True)
        if check_result.returncode != 0:
            return jsonify({'success': False, 'error': f'User {username} does not exist'})
        
        result = subprocess.run(['sudo', 'userdel', '-r', username], 
                              capture_output=True, text=True)
        
        if result.returncode != 0:
            return jsonify({'success': False, 'error': f'Failed to delete user: {result.stderr}'})
        
        return jsonify({
            'success': True,
            'output': f'✅ User {username} deleted successfully (including home directory)'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/reset-password', methods=['POST'])
def reset_password():
    """Reset Ubuntu user password"""
    try:
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            return jsonify({'success': False, 'error': 'Username and password are required'})
        
        # Check if user exists
        check_result = subprocess.run(['id', username], capture_output=True, text=True)
        if check_result.returncode != 0:
            return jsonify({'success': False, 'error': f'User {username} does not exist'})
        
        # Set password
        passwd_process = subprocess.Popen(['sudo', 'passwd', username], 
                                        stdin=subprocess.PIPE, 
                                        stdout=subprocess.PIPE, 
                                        stderr=subprocess.PIPE, 
                                        text=True)
        
        stdout, stderr = passwd_process.communicate(input=f'{password}\n{password}\n')
        
        if passwd_process.returncode != 0:
            return jsonify({'success': False, 'error': f'Failed to reset password: {stderr}'})
        
        return jsonify({
            'success': True,
            'output': f'✅ Password reset successfully for user {username}'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

# ============================================================================
# SYSTEM STATUS & UTILITIES
# ============================================================================

@app.route('/status')
def status():
    """SnailyCAD system status check"""
    try:
        # Check if SnailyCAD directory exists and is accessible
        snailycad_status = os.path.exists('/home/snaily-cadv4') and os.access('/home/snaily-cadv4', os.R_OK)
        
        # Check if .env file exists
        env_status = os.path.exists(ENV_FILE_PATH)
        
        # Check SnailyCAD service
        snailycad_service_status = False
        try:
            result = subprocess.run(['systemctl', 'is-active', 'snailycad'], 
                                  capture_output=True, text=True, timeout=10)
            snailycad_service_status = result.stdout.strip() == 'active'
        except:
            pass
        
        # Check PostgreSQL
        postgres_status = False
        try:
            result = subprocess.run(['systemctl', 'is-active', 'postgresql'], 
                                  capture_output=True, text=True, timeout=10)
            postgres_status = result.stdout.strip() == 'active'
        except:
            pass
        
        # Check Nginx
        nginx_status = False
        try:
            result = subprocess.run(['systemctl', 'is-active', 'nginx'], 
                                  capture_output=True, text=True, timeout=10)
            nginx_status = result.stdout.strip() == 'active'
        except:
            pass
        
        # Check Cloudflare tunnel
        cloudflared_status = False
        try:
            result = subprocess.run(['systemctl', 'is-active', 'cloudflared'], 
                                  capture_output=True, text=True, timeout=10)
            cloudflared_status = result.stdout.strip() == 'active'
        except:
            pass
        
        return jsonify({
            'snailycad_directory': snailycad_status,
            'env_file': env_status,
            'nginx': nginx_status,
            'snailycad_service': snailycad_service_status,
            'postgres': postgres_status,
            'cloudflare_tunnel': cloudflared_status,
            'overall_status': all([snailycad_status, env_status, snailycad_service_status, postgres_status])
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'snailycad_directory': False,
            'env_file': False,
            'nginx': False,
            'snailycad_service': False,
            'postgres': False,
            'cloudflare_tunnel': False,
            'overall_status': False
        })

@app.route('/test-endpoint', methods=['GET', 'POST'])
def test_endpoint():
    """Test endpoint for debugging"""
    try:
        return jsonify({
            'success': True,
            'message': 'Admin panel backend is working correctly!',
            'method': request.method,
            'timestamp': datetime.now().isoformat(),
            'ip': request.remote_addr,
            'user_agent': request.headers.get('User-Agent', 'Unknown')
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

# ============================================================================
# APPLICATION STARTUP
# ============================================================================

if __name__ == '__main__':
    # Ensure the .env file exists
    if not os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, 'w') as f:
                f.write("# SnailyCAD Environment Configuration\n")
                f.write("# Add your environment variables below\n\n")
        except:
            pass
    
    app.run(host='0.0.0.0', port=5001, debug=True)