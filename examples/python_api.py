"""Use the kit from Python (runs against the mock backend, no robot needed).

    python examples/python_api.py
"""

from unitree_dev_kit.agent import Agent
from unitree_dev_kit.config import load_config, with_overrides
from unitree_dev_kit.robot import make_controller, parser_for

config = with_overrides(load_config(), model="go2", backend="mock")
controller = make_controller(config)
controller.driver.connect()

# 1. Direct API: motion needs confirmed=True (a human decision), params are clamped.
print(controller.request("stand_up", confirmed=True).message)
result = controller.request("move", {"vx": 1.5, "seconds": 2.0}, confirmed=True)
print(result.message, result.data)  # vx clamped to safety.max_linear_speed

# 2. Agent: plug in any ASR output here. Stop phrases always win.
agent = Agent(controller, parser_for("go2"), "go2")
for text in ("左を向いて", "はい", "バッテリーは", "止まれ"):
    print(f"> {text}\n{agent.handle(text).reply}")

print(controller.driver.state())
controller.driver.close()
