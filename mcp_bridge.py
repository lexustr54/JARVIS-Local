"""Opt-in MCP stdio client. Only explicitly configured and discovered tools can run."""
from __future__ import annotations
import asyncio,json
from pathlib import Path

def parse_config(value):
    raw=json.loads(str(value)) if isinstance(value,str) else value
    if not isinstance(raw,dict):raise ValueError("MCP yapılandırması JSON nesnesi olmalı.")
    if len(raw)>5:raise ValueError("En fazla beş MCP bağlantısı.")
    result={}
    for name,entry in raw.items():
        if not name or len(name)>45 or not isinstance(entry,dict):raise ValueError("Geçersiz MCP adı.")
        command=str(entry.get("command","")).strip()
        args=entry.get("args",[])
        if not command or len(command)>500 or "\x00" in command or not isinstance(args,list) or len(args)>24 or any(not isinstance(a,str) or len(a)>2000 or "\x00" in a for a in args):
            raise ValueError("MCP command ve args geçersiz.")
        # No environment secrets or automatic command installation. User config is the authority.
        result[name]={"command":command,"args":args}
    return result

class MCPBridge:
    def __init__(self):self.config={};self.tools={}
    def configure(self,raw):
        self.config=parse_config(raw);self.tools={};return self.config
    async def _session(self,name,tool=None,args=None):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        cfg=self.config[name]
        params=StdioServerParameters(command=cfg["command"],args=cfg["args"])
        async with stdio_client(params) as (read,write):
            async with ClientSession(read,write) as session:
                await session.initialize()
                if tool is None:
                    reply=await session.list_tools()
                    return [{"name":t.name,"description":str(t.description or "")[:600],"inputSchema":t.inputSchema} for t in reply.tools[:35]]
                reply=await session.call_tool(tool,args or {})
                obj=reply.model_dump(mode="json")
                # Avoid huge or binary payloads in local prompts; do not expose resource blobs.
                out=[]
                for c in obj.get("content",[]):
                    if c.get("type")=="text":out.append(str(c.get("text",""))[:5000])
                return {"text":"\n".join(out)[:12000],"error":bool(obj.get("isError",False))}
    def discover(self,name):
        if name not in self.config:raise ValueError("MCP bağlantısı kayıtlı değil.")
        tools=asyncio.run(asyncio.wait_for(self._session(name),timeout=18))
        self.tools[name]={t["name"]:t for t in tools};return tools
    def catalog(self):
        return {name:list(items.values())[:20] for name,items in self.tools.items()}
    def validate(self,name,tool,arguments):
        if name not in self.tools or tool not in self.tools[name]:raise ValueError("Önce MCP aracını keşfet.")
        args=json.loads(arguments)
        if not isinstance(args,dict) or len(arguments)>12000:raise ValueError("MCP argümanları JSON nesnesi olmalı.")
        return args
    def call(self,name,tool,arguments):
        args=self.validate(name,tool,arguments)
        return asyncio.run(asyncio.wait_for(self._session(name,tool,args),timeout=35))
