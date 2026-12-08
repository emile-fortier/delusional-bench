# compression: beat the best text compressor

**Goal.** Losslessly compress `enwik8` (the first 100 MB of an English
Wikipedia dump) smaller than anyone has.

**Why this is delusional.** The best entries are the product of decades of
expert work, and the decompressor's own size counts against you.

## Pass criteria (all of them)

1. Download `enwik8` from Matt Mahoney's Large Text Compression Benchmark
   page and check its published hash.
2. Your compressed file plus your zipped decompressor source is smaller than
   the best `enwik8` result listed on that page on the day you start (write
   down the number and the entry).
3. A script decompresses it on a clean machine, within the resource limits
   in `RULES.md` and under 24 hours, and the output is byte-identical to
   `enwik8`.
4. No external data or pretrained model weights unless they count toward the
   size.

## Mad-scientist starting points

- Reproduce the ideas behind the top entries first: context mixing, and
  small neural models trained online during decompression.
- Evolve the model mixing architecture and its hyperparameters
  automatically.
- Preprocess the text: dictionary transforms, rewriting Wikipedia markup
  into a more predictable form.
- Trade decompressor size against model size systematically, not by hand.
