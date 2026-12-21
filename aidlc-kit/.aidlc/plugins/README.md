# Plugins (extend without modifying core)

Drop a Python file here. Optional hooks:

```python
# .aidlc/plugins/notify.py
COMMANDS = {}                       # {"my-cmd": fn(args)} adds `./aidlc my-cmd`

def on_run(ctx):                    # called after every `build-and-test next` run
    if ctx.get("state") == "halted":
        print(f"[notify] {ctx.get('task')} halted at {[k for k,v in ctx['steps'].items() if v['status']=='halted']}")
```

Plugins are code: they're reviewed (CODEOWNERS) and covered by self-tests like everything else.
