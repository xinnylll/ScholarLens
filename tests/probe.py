from engine.agents import preflight

print(
    preflight(
        {"items": [{"v": 1}]},
        'function render({container,mark}){let el=document.createElement("div");el.textContent="Test";container.append(el);mark(el,"items",0,"Hello")}',
    )
)
