import sys
sys.path.insert(0, '.')
from backend import minimax_client
import inspect
src = inspect.getsource(minimax_client)
src = inspect.cleandoc(src)  # this removes common leading whitespace

# Too complex, let's just edit the file directly
import re
with open('backend/minimax_client.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the function signature, add tools param
for i, line in enumerate(lines):
    if 'max_retries: int = 3' in line and 'tools' not in line:
        indent = line[:len(line) - len(line.lstrip())]
        lines[i] = line.rstrip() + ',\n' + indent + 'tools: list = None\n'
        break

# Find payload building, add tools
for i, line in enumerate(lines):
    if line.strip() == 'if system:' and 'payload["system"]' in''.join(lines[i:i+3]):
        indent = line[:len(line)-len(line.lstrip())]
        lines.insert(i, indent + 'if tools:\n' + indent + '\tpayload["tools"] = tools\n\n')
        break

# Find tool_use init
for i, line in enumerate(lines):
    if 'thinking_content = ""' in line and 'tool_use' not in line:
        indent = line[:len(line)-len(line.lstrip())]
        lines.insert(i+1, indent + 'tool_use = {}\n')
        break

# Find tool_use in response parsing
for i, line in enumerate(lines):
    if 'elif block.get("type") == "thinking":' in line:
        indent = line[:len(line)-len(line.lstrip())]
        tool_line = indent + 'elif block.get("type") == "tool_use":\n'
        tool_line += indent + '\ttool_use = block.get("input", {})\n'
        tool_line += indent + '\ttool_use["name"] = block.get("name", "")\n'
        lines.insert(i+2, '\n' + tool_line)
        break

# Add stop_reason to return
for i, line in enumerate(lines):
    if '"thinking": thinking_content' in line:
        indent = line[:len(line)-len(line.lstrip())]
        lines[i] = indent + '"thinking": thinking_content,\n'
        indent2 = line[:len(line)-len(line.lstrip())-4]
        lines.insert(i+1, indent2 + '}\n')
        lines.insert(i+2, indent2 + '],\n')
        lines.insert(i+3, indent2 + '"stop_reason": result.get("stop_reason", "end_turn")\n')
        lines.insert(i+4, indent2 + '}')
        break

with open('backend/minimax_client.py', 'w', encoding='utf-8', newline='\n') as f:
    f.writelines(lines)

print('tools patch applied')
