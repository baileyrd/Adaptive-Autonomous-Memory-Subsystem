"""Historical one-shot invocation. Ordinary replay uses the recorded response."""

import hashlib
import json
import sys
from pathlib import Path

from llama_cpp import Llama

prompt = Path("input.txt").read_bytes()
assert hashlib.sha256(prompt).hexdigest() == "dce2c1aeaa780dad21c6e47dc11bd029ae215745d0269f775e18180181a2d434"
weights = Path(sys.argv[1])
with weights.open("rb") as file:
    assert hashlib.file_digest(file, "sha256").hexdigest() == "48f4925de3417c3e259c5b460024ec9907458c52c9a7aab81269a4befd473e5e"
llm = Llama(model_path=str(weights), n_ctx=4096, n_threads=4, n_threads_batch=4, seed=126, verbose=False)
tokens = llm.tokenize(prompt, add_bos=False, special=True)
with Path("response.txt").open("xb") as out:
    completion = llm.create_completion(
        tokens, max_tokens=640, temperature=0, seed=126, repeat_penalty=1, stop=["<|im_end|>"]
    )
    out.write(completion["choices"][0]["text"].encode("utf-8"))
Path("completion.json").write_text(json.dumps(completion, ensure_ascii=False, indent=2) + "\n")
