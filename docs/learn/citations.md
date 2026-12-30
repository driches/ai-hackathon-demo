# How trustworthy is a citation?

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

A model can copy a genuine phrase and make a false claim in the same
sentence. To check a briefing, follow its numbers back to the source and
then read the source in context.

## Three numbers, three jobs

You can follow along without installing anything. For **“How heavy were
the CubeSats?”**, the [ranking experiment](retrieval.md#run-the-experiment)
puts the reviewed note first and the useful PDF page second. Imagine the
model uses only that second passage.

```mermaid
flowchart TD
    accTitle: One passage with three numbers
    accDescr: Source 2 is the second search result, from PDF page 20. Citing it first gives it reference number 1.
    S["Source 2"] -->|Came from| P["PDF page 20"]
    S -->|Cited first| R["Reference 1"]
```

- **Source 2** identifies the second passage in this request. That number
  can change when you rephrase the question.
- **Page 20** locates the passage in this edition of the Artemis I press kit.
  The cover and any blanks count.
- **[1]** labels the first reference used in the answer. Another point
  using that same citation can reuse the number.

The app keeps the filename and page numbers locally. Reordering the
passages after asking the model would break the connection. You can
[try both wordings in Python](../tutorial-build.md#watch-the-source-number-change).

## Look inside the check

For each point, [the renderer](../../common/answers.py) checks that the
source exists and the statement has no supplied citation labels or web
links. The app asks for at least three consecutive words from the selected
text. The checker counts space-separated pieces and looks for the exact
sequence of characters, so a quote can start or end inside a word.
If one point fails, the program rejects the entire draft.

Sometimes that text is a human-written summary. Open the original PDF
when the distinction matters. The link in a citation with several pages
opens the first page listed. A later page may contain the sentence you need.

## Audit a claim in four passes

Consider the sentence **“Each CubeSat weighed exactly 25 pounds.”**

1. **Locate the source.** Open [Artemis I page 20](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=20)
   and find the heading *CubeSats*.
2. **Look for a qualifier.** The page says *about*. Replace *exactly*
   with *about*.
3. **Check the scope.** The passage describes the CubeSats in this mission
   kit. Avoid turning it into a statement about every CubeSat ever built.
4. **Check the kind of document.** This was a press kit explaining plans.
   Phrase your answer as a description from that kit.

A supported version is **“The Artemis I press kit describes its CubeSats
as weighing about 25 pounds (11 kilograms) each.”**

## Try a harder case

The [reviewed note](../../knowledge/artemis-i.md) says NASA expected
temperatures up to 5,000 °F. A generated sentence says “The measured
peak was 5,000 °F.” It supplies the genuine phrase *temperatures up to
5,000 °F*.

**Would you publish the sentence?** The quote check can pass, but
[page 10](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=10)
describes anticipated conditions. A measured peak requires flight data.
When a source cannot settle a question, name the missing evidence.

**Next** · [Turn these checks into tests](testing.md)
