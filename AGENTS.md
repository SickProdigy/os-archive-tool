# OS archive tool

Keep the primary checkout on main. The archive is ../../Operating-Systems on the same shared Debian storage. Image files and runtime reports belong outside Git.

Use publisher metadata and exact architecture/edition matching. Never silently replace a board image with another board or update legacy Windows/macOS VM archives from third-party repacks. Keep unsupported products explicit in catalog.json.

Monthly means once per UTC calendar month, checked daily by the Compose daemon. The user approved organizing the archive into Installers, ARM, Recovery, Tools, Virtual-Machines and Legacy. Catalog path fields define exact edition/device destinations. Keep publisher file formats unchanged. Archive previous media under Legacy only after a verified replacement; never prune files or unpack VM bundles automatically.

organize.py handles the original layout with a read-only preview by default and explicit --apply. It validates source/destination boundaries and collisions before renaming and records private move plans, inventories and verification under the archive's .organization directory. Keep these local inventories out of Git. Future moves must preserve bundled relative paths and all bytes.

Run python -m unittest discover -s tests and python archive.py check for relevant providers before publishing changes. Provider errors must remain visible and produce a failing exit code for one-shot runs.
