import torch

# Force Transformers VITS to use the legacy weight_norm API.
# MMS checkpoints contain weight_g / weight_v.
if hasattr(torch.nn.utils.parametrizations, "weight_norm"):
    delattr(torch.nn.utils.parametrizations, "weight_norm")

import transformers
from transformers import AutoProcessor, VitsModel

print("Transformers:", transformers.__version__)
print("Torch:", torch.__version__)
print(
    "Legacy weight_norm:",
    not hasattr(torch.nn.utils.parametrizations, "weight_norm"),
)

processor = AutoProcessor.from_pretrained("facebook/mms-tts-kin")
model, info = VitsModel.from_pretrained(
    "facebook/mms-tts-kin",
    output_loading_info=True,
)

print()
print("MMS LEGACY WEIGHT-NORM CHECK")
print("============================")
print("Model:", type(model).__name__)
print("Parameters:", sum(p.numel() for p in model.parameters()))
print("Unexpected:", len(info["unexpected_keys"]))
print("Missing:", len(info["missing_keys"]))
print("Mismatched:", len(info.get("mismatched_keys", [])))
print("Errors:", len(info["error_msgs"]))

if info["unexpected_keys"]:
    print()
    print("Example unexpected keys:")
    for key in info["unexpected_keys"][:10]:
        print(" ", key)

if info["missing_keys"]:
    print()
    print("Example missing keys:")
    for key in info["missing_keys"][:10]:
        print(" ", key)

print()
if not (
    info["unexpected_keys"]
    or info["missing_keys"]
    or info.get("mismatched_keys", [])
):
    print("STATUS: LEGACY CHECKPOINT LOADED CLEANLY")
else:
    print("STATUS: CHECKPOINT STILL HAS KEY MISMATCHES")
