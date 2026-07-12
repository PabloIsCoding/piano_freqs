# piano_freqs
A vibe-coded script to generate images of a piano with labeled frequencies and notes

It produces output such as this:

![](out/piano_notes_frequencies_en_2rows.svg)

But it also supports different layouts (for smartphones) and locales:
![](out/piano_notes_frequencies_es_4rows.svg)

Example usage:

```python
python piano_frequency_chart.py --lang es --rows 3
```

To see more options, do:

```python
python piano_frequency_chart.py --help
```

Locales currently supported: en, es
