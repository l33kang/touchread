import math

data = [
    [54, 53.11, 7028.40, 0.5228, 0.7468],
    [55, 51.89, 6697.04, 1.1673, 1.1673],
    [119, 53.45, 7216.48, 1.1670, 0.9482],
    [163, 50.11, 6309.21, 1.4214, 1.0870],
    [197, 48.42, 5773.58, 1.0290, 0.5613],
]

print("\nPREPROCESSING IMPROVEMENT")
print("=" * 75)
print(f"{'Page':<10}{'Contrast':>12}{'Sharpness':>14}{'Original CER':>16}{'Threshold CER':>17}{'Improvement':>15}")

for page, contrast, sharpness, original, threshold in data:
    improvement = original - threshold
    print(
        f"{page:<10}{contrast:>12.2f}{sharpness:>14.2f}"
        f"{original:>15.4f}%{threshold:>16.4f}%{improvement:>14.4f}%"
    )

def correlation(x, y):
    mx = sum(x) / len(x)
    my = sum(y) / len(y)

    numerator = sum((a - mx) * (b - my) for a, b in zip(x, y))
    denominator = math.sqrt(
        sum((a - mx) ** 2 for a in x) *
        sum((b - my) ** 2 for b in y)
    )

    return numerator / denominator if denominator else float("nan")

contrast = [row[1] for row in data]
sharpness = [row[2] for row in data]
improvement = [row[3] - row[4] for row in data]

print("\nCORRELATION WITH CER IMPROVEMENT")
print("Contrast:", round(correlation(contrast, improvement), 3))
print("Sharpness:", round(correlation(sharpness, improvement), 3))
print("\nPositive improvement means thresholding reduced CER.")
