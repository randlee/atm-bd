"""Allow hooks to invoke this installation through its Python interpreter."""

from .cli import main

raise SystemExit(main())
