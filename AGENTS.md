# OS archive tool

Keep the primary checkout on main. The archive is ../../Operating-Systems on the same shared Debian storage. Image files and runtime reports belong outside Git.

Use publisher metadata and exact architecture/edition matching. Never silently replace a board image with another board or update legacy Windows/macOS VM archives from third-party repacks. Keep unsupported products explicit in catalog.json.

Monthly means once per UTC calendar month, checked daily by the Compose daemon. Preserve pre-existing files and older downloaded releases; pruning/migration requires a separately reviewed change.

Run python -m unittest discover -s tests and python archive.py check for relevant providers before publishing changes. Provider errors must remain visible and produce a failing exit code for one-shot runs.
