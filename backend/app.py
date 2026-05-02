import eventlet
eventlet.monkey_patch()

from flask import Flask, request, jsonify, Response, send_file
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, decode_token
from flask_socketio import SocketIO, emit, disconnect
from flask_cors import CORS
import paramiko
import io
import threading
import time
import re
import os
import zipfile
import tempfile
import shutil
from werkzeug.utils import secure_filename
from typing import Dict, Any
from config import Config
from models import db, User, SSHKey

jwt = JWTManager()
socketio = SocketIO(cors_allowed_origins="*", async_mode='eventlet')

ssh_sessions: Dict[str, Dict[str, Any]] = {}

class SSHClient:
    def __init__(self, sid):
        self.sid = sid
        self.client = None
        self.channel = None
        self.sftp = None
        self.thread = None
        self.running = False

    def connect(self, host, port, username, password=None, private_key=None, passphrase=None):
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            if private_key:
                pkey = paramiko.RSAKey.from_private_key(
                    io.StringIO(private_key),
                    password=passphrase
                )
                self.client.connect(
                    hostname=host,
                    port=port,
                    username=username,
                    pkey=pkey,
                    timeout=10
                )
            else:
                self.client.connect(
                    hostname=host,
                    port=port,
                    username=username,
                    password=password,
                    timeout=10
                )

            self.channel = self.client.invoke_shell(term='xterm', width=120, height=40)
            try:
                self.sftp = self.client.open_sftp()
            except Exception as e:
                print(f"SFTP initialization warning: {e}")
            self.running = True
            self.thread = threading.Thread(target=self._receive_data)
            self.thread.daemon = True
            self.thread.start()

            return True, "连接成功"
        except paramiko.AuthenticationException:
            return False, "身份验证失败"
        except paramiko.SSHException as e:
            return False, f"SSH错误: {str(e)}"
        except Exception as e:
            return False, f"连接失败: {str(e)}"

    def _receive_data(self):
        while self.running and self.channel:
            try:
                if self.channel.recv_ready():
                    data = self.channel.recv(4096).decode('utf-8', errors='replace')
                    socketio.emit('ssh_output', {'data': data}, room=self.sid)
                else:
                    time.sleep(0.05)
            except Exception as e:
                socketio.emit('ssh_output', {'data': f'\r\n[错误: {str(e)}]\r\n'}, room=self.sid)
                break

    def send_data(self, data):
        if self.channel and self.running:
            self.channel.send(data)
            return True
        return False

    def resize(self, width, height):
        if self.channel:
            self.channel.resize_pty(width=width, height=height)

    def close(self):
        self.running = False
        if self.sftp:
            try:
                self.sftp.close()
                self.sftp = None
            except:
                pass
        if self.channel:
            try:
                self.channel.close()
            except:
                pass
        if self.client:
            try:
                self.client.close()
            except:
                pass

    def execute_command(self, command):
        if not self.client:
            return None
        try:
            stdin, stdout, stderr = self.client.exec_command(command, timeout=10)
            output = stdout.read().decode('utf-8', errors='replace')
            error = stderr.read().decode('utf-8', errors='replace')
            return output if output else error
        except Exception as e:
            return None

    def get_system_info(self):
        if not self.client:
            return None
        
        info = {
            'hostname': 'Unknown',
            'kernel': 'Unknown',
            'uptime': 'Unknown',
            'os': 'Unknown'
        }
        
        hostname = self.execute_command('hostname')
        if hostname:
            info['hostname'] = hostname.strip()
        
        uname = self.execute_command('uname -a')
        if uname:
            parts = uname.split()
            if len(parts) >= 3:
                info['kernel'] = parts[2]
        
        uptime = self.execute_command('uptime -p 2>/dev/null || uptime')
        if uptime:
            info['uptime'] = uptime.strip()
        
        os_release = self.execute_command('cat /etc/os-release 2>/dev/null || echo "Unknown"')
        if os_release and 'PRETTY_NAME' in os_release:
            match = re.search(r'PRETTY_NAME="([^"]+)"', os_release)
            if match:
                info['os'] = match.group(1)
        
        return info

    def get_cpu_memory(self):
        if not self.client:
            return None
        
        result = {
            'cpu_usage': 0,
            'cpu_cores': 0,
            'memory_total': 0,
            'memory_used': 0,
            'memory_free': 0,
            'memory_percent': 0,
            'swap_total': 0,
            'swap_used': 0,
            'swap_percent': 0
        }
        
        mem_info = self.execute_command('cat /proc/meminfo 2>/dev/null')
        if mem_info:
            for line in mem_info.strip().split('\n'):
                parts = line.split()
                if len(parts) >= 2:
                    key = parts[0].rstrip(':')
                    try:
                        value_kb = int(parts[1])
                        value_mb = value_kb // 1024
                        if key == 'MemTotal':
                            result['memory_total'] = value_mb
                        elif key == 'MemFree':
                            result['memory_free'] = value_mb
                        elif key == 'MemAvailable':
                            result['memory_available'] = value_mb
                        elif key == 'SwapTotal':
                            result['swap_total'] = value_mb
                        elif key == 'SwapFree':
                            result['swap_free'] = value_mb
                    except:
                        pass
            
            if result['memory_total'] > 0:
                if 'memory_available' in result:
                    used = result['memory_total'] - result['memory_available']
                else:
                    used = result['memory_total'] - result['memory_free']
                result['memory_used'] = used
                result['memory_percent'] = round((used / result['memory_total']) * 100, 1)
            
            if result['swap_total'] > 0:
                swap_used = result['swap_total'] - result.get('swap_free', 0)
                result['swap_used'] = swap_used
                result['swap_percent'] = round((swap_used / result['swap_total']) * 100, 1)
        
        if result['memory_total'] == 0:
            mem_info = self.execute_command('free -m 2>/dev/null')
            if mem_info:
                lines = mem_info.strip().split('\n')
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 3:
                        if parts[0] == 'Mem:':
                            result['memory_total'] = int(parts[1]) if parts[1].isdigit() else 0
                            result['memory_used'] = int(parts[2]) if parts[2].isdigit() else 0
                            result['memory_free'] = int(parts[3]) if parts[3].isdigit() else 0
                            if result['memory_total'] > 0:
                                result['memory_percent'] = round((result['memory_used'] / result['memory_total']) * 100, 1)
                        elif parts[0] == 'Swap:':
                            result['swap_total'] = int(parts[1]) if parts[1].isdigit() else 0
                            result['swap_used'] = int(parts[2]) if parts[2].isdigit() else 0
                            if result['swap_total'] > 0:
                                result['swap_percent'] = round((result['swap_used'] / result['swap_total']) * 100, 1)
        
        nproc = self.execute_command('nproc 2>/dev/null || grep -c ^processor /proc/cpuinfo 2>/dev/null || echo 1')
        if nproc:
            result['cpu_cores'] = int(nproc.strip()) if nproc.strip().isdigit() else 1
        
        load_avg = self.execute_command('cat /proc/loadavg 2>/dev/null')
        if load_avg:
            parts = load_avg.strip().split()
            if len(parts) >= 3:
                try:
                    load_1m = float(parts[0])
                    if result['cpu_cores'] > 0:
                        result['cpu_usage'] = round((load_1m / result['cpu_cores']) * 100, 1)
                        if result['cpu_usage'] > 100:
                            result['cpu_usage'] = 100
                except:
                    pass
        
        if result['cpu_usage'] == 0:
            top_output = self.execute_command('top -bn1 2>/dev/null | head -20')
            if top_output:
                for line in top_output.strip().split('\n'):
                    if '%Cpu' in line or 'Cpu(s)' in line:
                        idle_match = re.search(r'(\d+\.?\d*)\s*id', line, re.IGNORECASE)
                        if idle_match:
                            try:
                                idle = float(idle_match.group(1))
                                result['cpu_usage'] = round(100 - idle, 1)
                                break
                            except:
                                pass
        
        if result['cpu_usage'] == 0:
            iostat = self.execute_command('iostat 2>/dev/null | head -20')
            if iostat:
                for line in iostat.strip().split('\n'):
                    if 'idle' in line.lower() and '%' in line:
                        parts = line.split()
                        for i, part in enumerate(parts):
                            if '%idle' in part or 'idle' in part.lower():
                                try:
                                    if i > 0:
                                        idle = float(parts[i-1] if '%' not in parts[i-1] else parts[i].replace('%idle', ''))
                                        result['cpu_usage'] = round(100 - idle, 1)
                                        break
                                except:
                                    pass
        
        return result

    def get_network_info(self):
        if not self.client:
            return None
        
        result = {
            'interfaces': [],
            'total_rx_bytes': 0,
            'total_tx_bytes': 0
        }
        
        ip_link = self.execute_command('ip -s link 2>/dev/null || ifconfig 2>/dev/null')
        if ip_link:
            if 'ip link' in ip_link or 'inet ' not in ip_link[:100]:
                lines = ip_link.strip().split('\n')
                current_iface = None
                for i, line in enumerate(lines):
                    if ':' in line and 'mtu' in line.lower() or (line.strip() and not line.startswith(' ') and ':' in line):
                        if current_iface:
                            result['interfaces'].append(current_iface)
                        parts = line.strip().split(':')
                        if len(parts) >= 2:
                            iface_name = parts[1].strip().split()[0].strip('@')
                            current_iface = {
                                'name': iface_name,
                                'rx_bytes': 0,
                                'tx_bytes': 0,
                                'rx_packets': 0,
                                'tx_packets': 0
                            }
                    elif current_iface and ('RX:' in line or 'TX:' in line or 'RX packets' in line):
                        numbers = re.findall(r'\d+', line)
                        if len(numbers) >= 4:
                            current_iface['rx_packets'] = int(numbers[0])
                            current_iface['tx_packets'] = int(numbers[2]) if len(numbers) > 2 else 0
                    elif current_iface and ('bytes' in line.lower() or 'RX bytes' in line):
                        bytes_match = re.findall(r'RX\s+bytes\s+(\d+)\s+.*?TX\s+bytes\s+(\d+)', line, re.IGNORECASE)
                        if bytes_match:
                            current_iface['rx_bytes'] = int(bytes_match[0][0])
                            current_iface['tx_bytes'] = int(bytes_match[0][1])
                
                if current_iface:
                    result['interfaces'].append(current_iface)
            else:
                sections = re.split(r'(\n\w+\s)', ip_link)
                i = 1
                while i < len(sections):
                    if sections[i].strip():
                        iface_name = sections[i].strip().rstrip(':')
                        content = sections[i+1] if i+1 < len(sections) else ''
                        full_content = sections[i] + content
                        
                        rx_match = re.search(r'RX packets\s+(\d+).*?bytes\s+(\d+)', full_content, re.DOTALL)
                        tx_match = re.search(r'TX packets\s+(\d+).*?bytes\s+(\d+)', full_content, re.DOTALL)
                        
                        iface = {
                            'name': iface_name,
                            'rx_bytes': int(rx_match.group(2)) if rx_match else 0,
                            'tx_bytes': int(tx_match.group(2)) if tx_match else 0,
                            'rx_packets': int(rx_match.group(1)) if rx_match else 0,
                            'tx_packets': int(tx_match.group(1)) if tx_match else 0
                        }
                        result['interfaces'].append(iface)
                    i += 2
        
        for iface in result['interfaces']:
            result['total_rx_bytes'] += iface['rx_bytes']
            result['total_tx_bytes'] += iface['tx_bytes']
        
        return result

    def get_process_list(self):
        if not self.client:
            return None
        
        result = {
            'processes': [],
            'total_processes': 0
        }
        
        ps_output = self.execute_command('ps aux --sort=-%mem,-%cpu 2>/dev/null | head -20')
        if ps_output:
            lines = ps_output.strip().split('\n')
            for i, line in enumerate(lines):
                if i == 0:
                    continue
                parts = line.split(None, 10)
                if len(parts) >= 11:
                    try:
                        cpu = float(parts[2]) if parts[2] else 0.0
                        mem = float(parts[3]) if parts[3] else 0.0
                        process = {
                            'user': parts[0],
                            'pid': int(parts[1]) if parts[1].isdigit() else 0,
                            'cpu': cpu,
                            'memory': mem,
                            'vsz': parts[4] if len(parts) > 4 else '',
                            'rss': parts[5] if len(parts) > 5 else '',
                            'tty': parts[6] if len(parts) > 6 else '',
                            'stat': parts[7] if len(parts) > 7 else '',
                            'start': parts[8] if len(parts) > 8 else '',
                            'time': parts[9] if len(parts) > 9 else '',
                            'command': parts[10] if len(parts) > 10 else ''
                        }
                        result['processes'].append(process)
                    except:
                        continue
        
        count = self.execute_command('ps aux | wc -l 2>/dev/null')
        if count:
            try:
                result['total_processes'] = int(count.strip()) - 1
            except:
                result['total_processes'] = len(result['processes'])
        
        return result

    def get_disk_usage(self):
        if not self.client:
            return None
        
        result = {
            'disks': [],
            'total_used': 0,
            'total_size': 0
        }
        
        df_output = self.execute_command('df -h 2>/dev/null')
        if df_output:
            lines = df_output.strip().split('\n')
            for i, line in enumerate(lines):
                if i == 0:
                    continue
                parts = line.split()
                if len(parts) >= 6:
                    disk = {
                        'filesystem': parts[0],
                        'size': parts[1],
                        'used': parts[2],
                        'available': parts[3],
                        'use_percent': parts[4],
                        'mounted': parts[5]
                    }
                    result['disks'].append(disk)
        
        return result

    def get_load_average(self):
        if not self.client:
            return None
        
        result = {
            'load_1m': 0.0,
            'load_5m': 0.0,
            'load_15m': 0.0,
            'running_processes': 0,
            'total_processes': 0
        }
        
        uptime = self.execute_command('cat /proc/loadavg 2>/dev/null || uptime')
        if uptime:
            if 'load average' in uptime.lower() or '平均负载' in uptime:
                matches = re.findall(r'(\d+\.\d+)\s*,\s*(\d+\.\d+)\s*,\s*(\d+\.\d+)', uptime)
                if matches:
                    result['load_1m'] = float(matches[0][0])
                    result['load_5m'] = float(matches[0][1])
                    result['load_15m'] = float(matches[0][2])
            else:
                parts = uptime.strip().split()
                if len(parts) >= 3:
                    try:
                        result['load_1m'] = float(parts[0])
                        result['load_5m'] = float(parts[1])
                        result['load_15m'] = float(parts[2])
                        if len(parts) >= 4:
                            proc_parts = parts[3].split('/')
                            if len(proc_parts) == 2:
                                result['running_processes'] = int(proc_parts[0])
                                result['total_processes'] = int(proc_parts[1])
                    except:
                        pass
        
        return result

    def get_file_list(self, path='.'):
        if not self.client:
            return None
        
        try:
            escaped_path = path.replace("'", "'\\''")
            output = self.execute_command(f"ls -la --time-style=long-iso '{escaped_path}' 2>/dev/null")
            
            if not output:
                return {'error': '无法访问该目录', 'files': [], 'path': path}
            
            lines = output.strip().split('\n')
            files = []
            
            for line in lines:
                if line.startswith('total'):
                    continue
                
                parts = line.split()
                if len(parts) < 7:
                    continue
                
                permissions = parts[0]
                is_dir = permissions.startswith('d')
                is_link = permissions.startswith('l')
                
                if len(parts) >= 8 and re.match(r'\d{4}-\d{2}-\d{2}', parts[5]):
                    name_start_idx = 7
                    modified = f"{parts[5]} {parts[6]}"
                else:
                    name_start_idx = 8
                    modified = f"{parts[5]} {parts[6]} {parts[7]}" if len(parts) >= 8 else ''
                
                if len(parts) > name_start_idx:
                    name = ' '.join(parts[name_start_idx:])
                    if is_link and ' -> ' in name:
                        name = name.split(' -> ')[0]
                    
                    file_type = 'directory' if is_dir else ('link' if is_link else 'file')
                    
                    extension = ''
                    if '.' in name and not is_dir:
                        extension = name.split('.')[-1].lower()
                    
                    file_info = {
                        'name': name,
                        'type': file_type,
                        'permissions': permissions,
                        'owner': parts[2] if len(parts) > 2 else '',
                        'group': parts[3] if len(parts) > 3 else '',
                        'size': int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0,
                        'modified': modified,
                        'extension': extension,
                        'full_path': f"{path.rstrip('/')}/{name}" if path != '/' else f"/{name}"
                    }
                    files.append(file_info)
            
            return {
                'path': path,
                'files': files,
                'error': None
            }
        except Exception as e:
            return {'error': str(e), 'files': [], 'path': path}

    def read_file_content(self, file_path):
        if not self.client:
            return None
        
        try:
            escaped_path = file_path.replace("'", "'\\''")
            
            size_output = self.execute_command(f"stat -c%s '{escaped_path}' 2>/dev/null")
            if size_output:
                try:
                    size = int(size_output.strip())
                    if size > 10 * 1024 * 1024:
                        return {'error': '文件过大，无法直接读取（超过10MB）', 'content': None}
                except:
                    pass
            
            output = self.execute_command(f"cat '{escaped_path}' 2>/dev/null")
            
            if output is None:
                return {'error': '无法读取文件', 'content': None}
            
            return {'content': output, 'error': None}
        except Exception as e:
            return {'error': str(e), 'content': None}

    def get_file_base64(self, file_path):
        if not self.client:
            return None
        
        try:
            escaped_path = file_path.replace("'", "'\\''")
            
            size_output = self.execute_command(f"stat -c%s '{escaped_path}' 2>/dev/null")
            if size_output:
                try:
                    size = int(size_output.strip())
                    if size > 100 * 1024 * 1024:
                        return {'error': '文件过大，无法直接读取（超过100MB）', 'content': None}
                except:
                    pass
            
            output = self.execute_command(f"base64 -w 0 '{escaped_path}' 2>/dev/null")
            
            if output is None:
                return {'error': '无法读取文件', 'content': None}
            
            return {'content': output.strip(), 'error': None}
        except Exception as e:
            return {'error': str(e), 'content': None}

    def get_current_directory(self):
        if not self.client:
            return '/'
        
        output = self.execute_command('pwd 2>/dev/null')
        if output:
            return output.strip()
        return '/'

    def get_home_directory(self):
        if not self.client:
            return '/'
        
        output = self.execute_command('echo $HOME 2>/dev/null')
        if output:
            return output.strip()
        return '/'

    def get_file_info(self, file_path):
        if not self.sftp:
            return None
        
        try:
            stat = self.sftp.stat(file_path)
            return {
                'size': stat.st_size,
                'mtime': stat.st_mtime,
                'atime': stat.st_atime,
                'uid': stat.st_uid,
                'gid': stat.st_gid,
                'mode': stat.st_mode
            }
        except Exception as e:
            print(f"Error getting file info: {e}")
            return None

    def get_file_stream(self, file_path, offset=0, length=None):
        if not self.sftp:
            return None
        
        try:
            remote_file = self.sftp.open(file_path, 'rb')
            remote_file.seek(offset)
            
            if length:
                data = remote_file.read(length)
            else:
                data = remote_file.read()
            
            remote_file.close()
            return data
        except Exception as e:
            print(f"Error getting file stream: {e}")
            return None

    def get_file_chunk_generator(self, file_path, chunk_size=64 * 1024):
        if not self.sftp:
            return
        
        try:
            remote_file = self.sftp.open(file_path, 'rb')
            while True:
                chunk = remote_file.read(chunk_size)
                if not chunk:
                    break
                yield chunk
            remote_file.close()
        except Exception as e:
            print(f"Error in file chunk generator: {e}")
            return

    def is_directory(self, path):
        if not self.sftp:
            try:
                escaped_path = path.replace("'", "'\\''")
                output = self.execute_command(f"test -d '{escaped_path}' && echo 'is_dir' || echo 'not_dir'")
                return output and 'is_dir' in output
            except:
                return False
        
        try:
            import stat
            file_stat = self.sftp.stat(path)
            return stat.S_ISDIR(file_stat.st_mode)
        except:
            return False

    def copy_file(self, source, target_dir):
        try:
            escaped_source = source.replace("'", "'\\''")
            escaped_target = target_dir.replace("'", "'\\''")
            
            if self.is_directory(source):
                output = self.execute_command(f"cp -r '{escaped_source}' '{escaped_target}'")
            else:
                output = self.execute_command(f"cp '{escaped_source}' '{escaped_target}'")
            
            return True, "复制成功"
        except Exception as e:
            return False, f"复制失败: {str(e)}"

    def move_file(self, source, target_dir):
        try:
            escaped_source = source.replace("'", "'\\''")
            escaped_target = target_dir.replace("'", "'\\''")
            
            output = self.execute_command(f"mv '{escaped_source}' '{escaped_target}'")
            
            return True, "移动成功"
        except Exception as e:
            return False, f"移动失败: {str(e)}"

    def rename_file(self, source, new_name):
        try:
            import os
            dir_name = os.path.dirname(source)
            escaped_source = source.replace("'", "'\\''")
            escaped_new_name = new_name.replace("'", "'\\''")
            
            if dir_name == '/':
                target = f"/{escaped_new_name}"
            else:
                escaped_dir_name = dir_name.replace("'", "'\\''")
                target = f"{escaped_dir_name}/{escaped_new_name}"
            
            output = self.execute_command(f"mv '{escaped_source}' '{target}'")
            
            return True, "重命名成功"
        except Exception as e:
            return False, f"重命名失败: {str(e)}"

    def count_files_in_directory(self, path):
        try:
            escaped_path = path.replace("'", "'\\''")
            output = self.execute_command(f"find '{escaped_path}' -type f | wc -l")
            
            if output:
                try:
                    count = int(output.strip())
                    return True, count
                except:
                    pass
            return False, 0
        except Exception as e:
            return False, 0

    def download_file_to_bytes(self, file_path):
        if not self.sftp:
            return None
        
        try:
            remote_file = self.sftp.open(file_path, 'rb')
            data = remote_file.read()
            remote_file.close()
            return data
        except Exception as e:
            print(f"Error downloading file: {e}")
            return None

    def download_folder_to_zip(self, folder_path, zip_buffer):
        if not self.sftp:
            return False
        
        try:
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
                self._add_folder_to_zip(zf, folder_path, folder_path)
            return True
        except Exception as e:
            print(f"Error downloading folder: {e}")
            return False

    def _add_folder_to_zip(self, zf, remote_folder, base_folder):
        try:
            escaped_path = remote_folder.replace("'", "'\\''")
            output = self.execute_command(f"ls -1 '{escaped_path}' 2>/dev/null")
            
            if not output:
                return
            
            files = output.strip().split('\n')
            
            for file_name in files:
                if not file_name:
                    continue
                
                remote_path = remote_folder.rstrip('/') + '/' + file_name
                
                if self.is_directory(remote_path):
                    arcname = os.path.relpath(remote_path, base_folder)
                    zf.writestr(arcname + '/', b'')
                    self._add_folder_to_zip(zf, remote_path, base_folder)
                else:
                    file_data = self.download_file_to_bytes(remote_path)
                    if file_data:
                        arcname = os.path.relpath(remote_path, base_folder)
                        zf.writestr(arcname, file_data)
        except Exception as e:
            print(f"Error adding folder to zip: {e}")

    def upload_file(self, local_file_path, remote_target_path):
        if not self.sftp:
            return False, "SFTP未连接"
        
        try:
            import os
            file_name = os.path.basename(local_file_path)
            remote_path = remote_target_path.rstrip('/') + '/' + file_name
            
            self.sftp.put(local_file_path, remote_path)
            
            return True, "上传成功"
        except Exception as e:
            return False, f"上传失败: {str(e)}"

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(app, supports_credentials=True)
    db.init_app(app)
    jwt.init_app(app)
    socketio.init_app(app)

    return app

app = create_app()

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'msg': '用户名和密码不能为空'}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'msg': '用户名已存在'}), 400
    
    user = User(username=data['username'])
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'msg': '注册成功'}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'msg': '用户名和密码不能为空'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    
    if not user or not user.check_password(data['password']):
        return jsonify({'msg': '用户名或密码错误'}), 401
    
    access_token = create_access_token(identity=user.id)
    return jsonify({
        'access_token': access_token,
        'username': user.username
    }), 200

@app.route('/api/user', methods=['GET'])
@jwt_required()
def get_user():
    user_id = get_jwt_identity()
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'msg': '用户不存在'}), 404
    
    return jsonify({
        'id': user.id,
        'username': user.username,
        'created_at': user.created_at.isoformat()
    }), 200

@app.route('/api/ssh-keys', methods=['GET', 'POST'])
@jwt_required()
def manage_ssh_keys():
    user_id = get_jwt_identity()
    
    if request.method == 'GET':
        keys = SSHKey.query.filter_by(user_id=user_id).all()
        return jsonify([key.to_dict() for key in keys]), 200
    
    if request.method == 'POST':
        data = request.get_json()
        
        if not data or 'name' not in data or 'host' not in data or 'username' not in data:
            return jsonify({'msg': '缺少必要字段'}), 400
        
        auth_type = data.get('auth_type', 'password')
        
        if auth_type == 'password' and 'password' not in data:
            return jsonify({'msg': '密码不能为空'}), 400
        
        if auth_type == 'key' and 'private_key' not in data:
            return jsonify({'msg': '私钥不能为空'}), 400
        
        key = SSHKey(
            user_id=user_id,
            name=data['name'],
            host=data['host'],
            port=data.get('port', 22),
            username=data['username'],
            auth_type=auth_type,
            password=data.get('password'),
            private_key=data.get('private_key'),
            passphrase=data.get('passphrase')
        )
        db.session.add(key)
        db.session.commit()
        
        return jsonify({'msg': '密钥保存成功', 'id': key.id}), 201

@app.route('/api/ssh-keys/<int:key_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def manage_ssh_key(key_id):
    user_id = get_jwt_identity()
    
    key = SSHKey.query.filter_by(id=key_id, user_id=user_id).first()
    
    if not key:
        return jsonify({'msg': '密钥不存在'}), 404
    
    if request.method == 'GET':
        return jsonify(key.to_dict()), 200
    
    if request.method == 'PUT':
        data = request.get_json()
        
        if 'name' in data:
            key.name = data['name']
        if 'host' in data:
            key.host = data['host']
        if 'port' in data:
            key.port = data['port']
        if 'username' in data:
            key.username = data['username']
        if 'auth_type' in data:
            key.auth_type = data['auth_type']
        if 'password' in data:
            key.password = data['password']
        if 'private_key' in data:
            key.private_key = data['private_key']
        if 'passphrase' in data:
            key.passphrase = data['passphrase']
        
        db.session.commit()
        return jsonify({'msg': '密钥更新成功'}), 200
    
    if request.method == 'DELETE':
        db.session.delete(key)
        db.session.commit()
        return jsonify({'msg': '密钥删除成功'}), 200

@app.route('/api/ssh-keys/<int:key_id>/connect', methods=['POST'])
@jwt_required()
def connect_with_key(key_id):
    user_id = get_jwt_identity()
    
    key = SSHKey.query.filter_by(id=key_id, user_id=user_id).first()
    
    if not key:
        return jsonify({'msg': '密钥不存在'}), 404
    
    return jsonify({
        'host': key.host,
        'port': key.port,
        'username': key.username,
        'auth_type': key.auth_type,
        'password': key.password,
        'private_key': key.private_key,
        'passphrase': key.passphrase
    }), 200

@socketio.on('connect')
def handle_connect():
    sid = request.sid
    ssh_sessions[sid] = {
        'client': None,
        'user_id': None
    }

@socketio.on('authenticate')
def handle_authenticate(data):
    sid = request.sid
    token = data.get('token')
    
    if not token:
        emit('auth_error', {'msg': '未提供token'})
        return
    
    try:
        decoded = decode_token(token)
        user_id = decoded['sub']
        ssh_sessions[sid]['user_id'] = user_id
        emit('auth_success', {'msg': '认证成功'})
    except Exception as e:
        emit('auth_error', {'msg': f'Token无效: {str(e)}'})

@socketio.on('ssh_connect')
def handle_ssh_connect(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session:
        emit('ssh_error', {'msg': '会话不存在'})
        return
    
    if not session.get('user_id'):
        emit('ssh_error', {'msg': '请先登录后再建立连接'})
        return
    
    host = data.get('host')
    port = data.get('port', 22)
    username = data.get('username')
    password = data.get('password')
    private_key = data.get('private_key')
    passphrase = data.get('passphrase')
    
    if not all([host, username]):
        emit('ssh_error', {'msg': '缺少必要连接信息'})
        return
    
    if session['client']:
        session['client'].close()
    
    ssh_client = SSHClient(sid)
    success, message = ssh_client.connect(
        host=host,
        port=port,
        username=username,
        password=password,
        private_key=private_key,
        passphrase=passphrase
    )
    
    if success:
        session['client'] = ssh_client
        emit('ssh_connected', {'msg': message})
    else:
        emit('ssh_error', {'msg': message})

@socketio.on('ssh_input')
def handle_ssh_input(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('ssh_error', {'msg': '未连接SSH'})
        return
    
    data_str = data.get('data')
    if data_str is not None:
        session['client'].send_data(data_str)

@socketio.on('ssh_resize')
def handle_ssh_resize(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        return
    
    width = data.get('width', 120)
    height = data.get('height', 40)
    session['client'].resize(width, height)

@socketio.on('ssh_disconnect')
def handle_ssh_disconnect():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if session and session['client']:
        session['client'].close()
        session['client'] = None
        emit('ssh_disconnected', {'msg': '已断开连接'})

@socketio.on('get_server_stats')
def handle_get_server_stats():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('server_stats', {
            'system': None,
            'cpu_memory': None,
            'network': None,
            'processes': None,
            'disk': None,
            'load': None
        }, room=sid)
        return
    
    client = session['client']
    
    try:
        system_info = client.get_system_info()
    except Exception:
        system_info = None
    
    try:
        cpu_memory = client.get_cpu_memory()
    except Exception:
        cpu_memory = None
    
    try:
        network_info = client.get_network_info()
    except Exception:
        network_info = None
    
    try:
        process_list = client.get_process_list()
    except Exception:
        process_list = None
    
    try:
        disk_usage = client.get_disk_usage()
    except Exception:
        disk_usage = None
    
    try:
        load_average = client.get_load_average()
    except Exception:
        load_average = None
    
    stats = {
        'system': system_info,
        'cpu_memory': cpu_memory,
        'network': network_info,
        'processes': process_list,
        'disk': disk_usage,
        'load': load_average
    }
    
    emit('server_stats', stats, room=sid)

@socketio.on('get_file_list')
def handle_get_file_list(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('file_list', {
            'path': data.get('path', '/'),
            'files': [],
            'error': '未连接SSH'
        }, room=sid)
        return
    
    path = data.get('path', '/')
    
    try:
        client = session['client']
        result = client.get_file_list(path)
        emit('file_list', result, room=sid)
    except Exception as e:
        emit('file_list', {
            'path': path,
            'files': [],
            'error': str(e)
        }, room=sid)

@socketio.on('read_file')
def handle_read_file(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('file_content', {
            'path': data.get('path', ''),
            'content': None,
            'error': '未连接SSH'
        }, room=sid)
        return
    
    file_path = data.get('path', '')
    
    if not file_path:
        emit('file_content', {
            'path': file_path,
            'content': None,
            'error': '文件路径不能为空'
        }, room=sid)
        return
    
    try:
        client = session['client']
        result = client.read_file_content(file_path)
        result['path'] = file_path
        emit('file_content', result, room=sid)
    except Exception as e:
        emit('file_content', {
            'path': file_path,
            'content': None,
            'error': str(e)
        }, room=sid)

@socketio.on('get_file_base64')
def handle_get_file_base64(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('file_base64', {
            'path': data.get('path', ''),
            'content': None,
            'error': '未连接SSH'
        }, room=sid)
        return
    
    file_path = data.get('path', '')
    
    if not file_path:
        emit('file_base64', {
            'path': file_path,
            'content': None,
            'error': '文件路径不能为空'
        }, room=sid)
        return
    
    try:
        client = session['client']
        result = client.get_file_base64(file_path)
        result['path'] = file_path
        emit('file_base64', result, room=sid)
    except Exception as e:
        emit('file_base64', {
            'path': file_path,
            'content': None,
            'error': str(e)
        }, room=sid)

@socketio.on('get_directory_info')
def handle_get_directory_info():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('directory_info', {
            'current': '/',
            'home': '/',
            'error': '未连接SSH'
        }, room=sid)
        return
    
    try:
        client = session['client']
        current = client.get_current_directory()
        home = client.get_home_directory()
        
        emit('directory_info', {
            'current': current,
            'home': home,
            'error': None
        }, room=sid)
    except Exception as e:
        emit('directory_info', {
            'current': '/',
            'home': '/',
            'error': str(e)
        }, room=sid)

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if session and session['client']:
        session['client'].close()
    
    if sid in ssh_sessions:
        del ssh_sessions[sid]

def get_mime_type(filename):
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    mime_map = {
        'jpg': 'image/jpeg',
        'jpeg': 'image/jpeg',
        'png': 'image/png',
        'gif': 'image/gif',
        'bmp': 'image/bmp',
        'webp': 'image/webp',
        'svg': 'image/svg+xml',
        'ico': 'image/x-icon',
        'mp4': 'video/mp4',
        'webm': 'video/webm',
        'ogg': 'video/ogg',
        'mov': 'video/quicktime',
        'avi': 'video/x-msvideo',
        'mkv': 'video/x-matroska',
        'mp3': 'audio/mpeg',
        'wav': 'audio/wav',
        'flac': 'audio/flac',
        'aac': 'audio/aac',
        'm4a': 'audio/mp4',
        'txt': 'text/plain',
        'html': 'text/html',
        'css': 'text/css',
        'js': 'application/javascript',
        'json': 'application/json',
        'pdf': 'application/pdf',
        'zip': 'application/zip',
        'rar': 'application/x-rar-compressed',
        '7z': 'application/x-7z-compressed'
    }
    return mime_map.get(ext, 'application/octet-stream')

@app.route('/api/file-stream')
@jwt_required(optional=True)
def file_stream():
    sid = request.args.get('sid', '')
    file_path = request.args.get('path', '')
    
    if not sid or not file_path:
        return jsonify({'error': '缺少必要参数'}), 400
    
    session = ssh_sessions.get(sid)
    if not session or not session['client']:
        return jsonify({'error': 'SSH会话不存在'}), 404
    
    client = session['client']
    file_info = client.get_file_info(file_path)
    
    if not file_info:
        return jsonify({'error': '文件不存在或无法访问'}), 404
    
    file_size = file_info['size']
    mime_type = get_mime_type(file_path)
    
    range_header = request.headers.get('Range', '')
    
    if range_header:
        match = re.match(r'bytes=(\d+)-(\d*)', range_header)
        if match:
            start = int(match.group(1))
            end_str = match.group(2)
            
            if end_str:
                end = int(end_str)
            else:
                end = file_size - 1
            
            if start > end or start >= file_size:
                return jsonify({'error': 'Range请求无效'}), 416
            
            length = end - start + 1
            data = client.get_file_stream(file_path, start, length)
            
            if data is None:
                return jsonify({'error': '读取文件失败'}), 500
            
            response = Response(
                data,
                206,
                mimetype=mime_type,
                direct_passthrough=True
            )
            response.headers.add('Content-Range', f'bytes {start}-{end}/{file_size}')
            response.headers.add('Accept-Ranges', 'bytes')
            response.headers.add('Content-Length', str(length))
            response.headers.add('Content-Disposition', f'inline; filename="{file_path.split("/")[-1]}"')
            response.headers.add('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
            return response
    
    def generate():
        for chunk in client.get_file_chunk_generator(file_path, 64 * 1024):
            yield chunk
    
    response = Response(
        generate(),
        mimetype=mime_type,
        direct_passthrough=True
    )
    response.headers.add('Accept-Ranges', 'bytes')
    response.headers.add('Content-Length', str(file_size))
    response.headers.add('Content-Disposition', f'inline; filename="{file_path.split("/")[-1]}"')
    response.headers.add('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
    return response

@app.route('/api/file-operation', methods=['POST'])
@jwt_required(optional=True)
def file_operation():
    data = request.get_json()
    
    if not data:
        return jsonify({'success': False, 'error': '缺少请求数据'}), 400
    
    sid = data.get('sid', '')
    action = data.get('action', '')
    source = data.get('source', '')
    target = data.get('target', '')
    new_name = data.get('newName', '')
    
    if not sid:
        return jsonify({'success': False, 'error': '缺少会话ID'}), 400
    
    if not action or not source:
        return jsonify({'success': False, 'error': '缺少必要参数'}), 400
    
    session = ssh_sessions.get(sid)
    if not session or not session['client']:
        return jsonify({'success': False, 'error': 'SSH会话不存在'}), 404
    
    client = session['client']
    
    try:
        if action == 'copy':
            if not target:
                return jsonify({'success': False, 'error': '缺少目标路径'}), 400
            success, message = client.copy_file(source, target)
            return jsonify({'success': success, 'error': message if not success else None})
        
        elif action == 'cut' or action == 'move':
            if not target:
                return jsonify({'success': False, 'error': '缺少目标路径'}), 400
            success, message = client.move_file(source, target)
            return jsonify({'success': success, 'error': message if not success else None})
        
        elif action == 'rename':
            if not new_name:
                return jsonify({'success': False, 'error': '缺少新名称'}), 400
            success, message = client.rename_file(source, new_name)
            return jsonify({'success': success, 'error': message if not success else None})
        
        else:
            return jsonify({'success': False, 'error': f'未知操作: {action}'}), 400
            
    except Exception as e:
        print(f"File operation error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/count-files', methods=['POST'])
@jwt_required(optional=True)
def count_files():
    data = request.get_json()
    
    if not data:
        return jsonify({'success': False, 'error': '缺少请求数据'}), 400
    
    sid = data.get('sid', '')
    path = data.get('path', '')
    
    if not sid or not path:
        return jsonify({'success': False, 'error': '缺少必要参数'}), 400
    
    session = ssh_sessions.get(sid)
    if not session or not session['client']:
        return jsonify({'success': False, 'error': 'SSH会话不存在'}), 404
    
    client = session['client']
    
    try:
        success, count = client.count_files_in_directory(path)
        return jsonify({'success': success, 'count': count, 'error': None if success else '统计文件数量失败'})
    except Exception as e:
        print(f"Count files error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/download-file')
@jwt_required(optional=True)
def download_file():
    sid = request.args.get('sid', '')
    file_path = request.args.get('path', '')
    
    if not sid or not file_path:
        return jsonify({'error': '缺少必要参数'}), 400
    
    session = ssh_sessions.get(sid)
    if not session or not session['client']:
        return jsonify({'error': 'SSH会话不存在'}), 404
    
    client = session['client']
    
    try:
        file_data = client.download_file_to_bytes(file_path)
        
        if file_data is None:
            return jsonify({'error': '文件下载失败'}), 500
        
        file_name = os.path.basename(file_path)
        mime_type = get_mime_type(file_path)
        
        return Response(
            file_data,
            mimetype=mime_type,
            headers={
                'Content-Disposition': f'attachment; filename="{file_name}"',
                'Content-Length': str(len(file_data))
            }
        )
    except Exception as e:
        print(f"Download file error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/download-folder')
@jwt_required(optional=True)
def download_folder():
    sid = request.args.get('sid', '')
    folder_path = request.args.get('path', '')
    
    if not sid or not folder_path:
        return jsonify({'error': '缺少必要参数'}), 400
    
    session = ssh_sessions.get(sid)
    if not session or not session['client']:
        return jsonify({'error': 'SSH会话不存在'}), 404
    
    client = session['client']
    
    try:
        zip_buffer = io.BytesIO()
        
        success = client.download_folder_to_zip(folder_path, zip_buffer)
        
        if not success:
            return jsonify({'error': '文件夹下载失败'}), 500
        
        zip_buffer.seek(0)
        
        folder_name = os.path.basename(folder_path.rstrip('/'))
        if not folder_name:
            folder_name = 'download'
        
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'{folder_name}.zip'
        )
    except Exception as e:
        print(f"Download folder error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/upload-file', methods=['POST'])
@jwt_required(optional=True)
def upload_file():
    try:
        sid = request.form.get('sid', '')
        target_path = request.form.get('targetPath', '/')
        
        if not sid:
            return jsonify({'success': False, 'error': '缺少会话ID'}), 400
        
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '没有上传文件'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'success': False, 'error': '没有选择文件'}), 400
        
        session = ssh_sessions.get(sid)
        if not session or not session['client']:
            return jsonify({'success': False, 'error': 'SSH会话不存在'}), 404
        
        client = session['client']
        
        temp_dir = tempfile.mkdtemp()
        try:
            filename = secure_filename(file.filename)
            local_path = os.path.join(temp_dir, filename)
            file.save(local_path)
            
            success, message = client.upload_file(local_path, target_path)
            
            return jsonify({'success': success, 'error': message if not success else None})
        finally:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
                
    except Exception as e:
        print(f"Upload file error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
