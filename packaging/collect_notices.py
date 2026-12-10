"""Collect installed distributions' license files for the Windows package."""
from importlib.metadata import distributions
from pathlib import Path
import shutil, sys
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
for d in distributions():
    name=d.metadata['Name']; dest=out / (name+'-'+d.version)
    files=[f for f in (d.files or []) if any(x in f.name.lower() for x in ('license','licence','copying','notice','copyright')) and d.locate_file(f).is_file()]
    if not files: continue
    for i,f in enumerate(files):
        dest.mkdir(exist_ok=True)
        shutil.copyfile(d.locate_file(f),dest/(str(i)+'-'+f.name))
