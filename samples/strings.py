name = "  ada lovelace  "
clean = name.strip()
print(clean.upper())
parts = clean.split(" ")
print(len(parts))
print(parts[0])
joined = "-".join(parts)
print(joined)
print(f"first={parts[0]} count={len(parts)}")
