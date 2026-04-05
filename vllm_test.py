from vllm import LLM, SamplingParams

# 1. Load model (keep it small at first)
llm = LLM(
    model="Qwen/Qwen2.5-1.5B-Instruct",
    dtype="half"
)

# 2. Define sampling behavior (robot-safe)
sampling_params = SamplingParams(
    temperature=0.0,
    max_tokens=128,
    stop=["}"]
)

# 3. Prompt
prompt = """
You must output ONLY valid JSON.

Schema:
{
  "task": "navigate",
  "destination": string,
  "constraints": {
    "avoid_stairs": boolean,
    "prefer_shortest": boolean
  },
  "clarify": string | null
}

User instruction:
Bring me to CAN 4, avoid stairs.
"""

# 4. Generate
outputs = llm.generate([prompt], sampling_params)

# 5. Print result
print(outputs[0].outputs[0].text)
