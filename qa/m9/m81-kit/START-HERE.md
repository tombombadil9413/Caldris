# Caldris M8.1 synthetic verification kit

This kit exercises the exact combined M8.1 candidate at `710220324f0fe82dc4937451566adf61d05d7c84` using the existing Alder Relay QA fixture. Use it for independent ChatGPT verification. Public player projections come from the selected viewer. The DM protocol, action templates, and historical reference archive are setup material.

Check the outer ZIP against its separately published SHA-256 before opening or running the bundled reader. From a newly extracted kit:

```sh
python3.12 -B reader/caldris.py verify-restore M81-synthetic-seed.zip m81-slot @M81-synthetic-seed.receipt.json
python3.12 -B m81-slot/caldris.py verify
python3.12 -B m81-slot/caldris.py look '{"viewer":"hero"}'
python3.12 -B m81-slot/caldris.py view '{"viewer":"hero","view":"sheet"}'
```

Python 3.13 also works. Use the exact runtime and a new slot for each verification. Ari Flint is the synthetic Dwarf with Field Scholar and fixture-prebound equipment. The player sheet is safe to share. No private campaign assets are included.
