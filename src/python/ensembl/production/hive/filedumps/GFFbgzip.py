#  See the NOTICE file distributed with this work for additional information
#  regarding copyright ownership.
#  Licensed under the Apache License, Version 2.0 (the "License");
#  you may not use this file except in compliance with the License.
#  You may obtain a copy of the License at
#      http://www.apache.org/licenses/LICENSE-2.0
#  Unless required by applicable law or agreed to in writing, software
#  distributed under the License is distributed on an "AS IS" BASIS,
#  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#  See the License for the specific language governing permissions and
#  limitations under the License.

"""
Sorts a GFF3/GTF dump, compresses it with bgzip and indexes it with tabix.

The dump is sorted in place (atomically, via a temporary file) so that the
.gz written later by Compress_File has the same order as the .bgz.
"""

import logging
import os
import subprocess
import tempfile
from pathlib import Path

import eHive


def relative_location(directory: Path, dump_dir) -> str:
    """Path of directory relative to the dump root, or absolute if outside it."""
    if dump_dir:
        try:
            return str(Path(directory).relative_to(dump_dir))
        except ValueError:
            pass
    return str(directory)


def sort_gff(filename: Path) -> None:
    """Sort features by seq_region, start, end; keep header lines on top.

    '##' directives come first (so '##gff-version 3' stays the first line),
    then '#!' lines, in their original order. '###' separators are dropped,
    as they are no longer meaningful once features are re-ordered.
    """
    directives, metadata = [], []
    with tempfile.NamedTemporaryFile("w", dir=filename.parent, prefix=f".{filename.name}.body.",
                                     delete=False) as body, open(filename) as src:
        body_name = body.name
        for line in src:
            if line.startswith("###"):
                continue
            if line.startswith("##FASTA"):
                raise ValueError(f"Embedded FASTA in GFF is not supported: {filename}")
            if line.startswith("##"):
                directives.append(line)
            elif line.startswith("#"):
                metadata.append(line)
            elif line.strip():
                body.write(line)

    sorted_name = f"{body_name}.sorted"
    try:
        subprocess.run(
            ["sort", "-t", "\t", "-k1,1", "-k4,4n", "-k5,5n", "-o", sorted_name, body_name],
            check=True, env={**os.environ, "LC_ALL": "C"},
        )
        with tempfile.NamedTemporaryFile("w", dir=filename.parent, prefix=f".{filename.name}.",
                                         delete=False) as out, open(sorted_name) as sorted_body:
            out_name = out.name
            out.writelines(directives)
            out.writelines(metadata)
            for line in sorted_body:
                out.write(line)
        os.replace(out_name, filename)
    finally:
        for tmp in (body_name, sorted_name):
            if os.path.exists(tmp):
                os.remove(tmp)


class GFFbgzip(eHive.BaseRunnable):
    def run(self):
        output_filename = Path(self.param_required("output_filename"))
        bgzip_filename = output_filename.with_name(output_filename.name + ".bgz")

        sort_gff(output_filename)

        with open(bgzip_filename, "wb") as bgz:
            subprocess.run(["bgzip", "-c", str(output_filename)], stdout=bgz, check=True)
        subprocess.run(["tabix", "-f", "-p", "gff", "-C", str(bgzip_filename)], check=True)

        output_location = relative_location(bgzip_filename.parent, self.param("dump_dir"))

        logging.info(f"Original file: {output_filename}")
        logging.info(f"Compressed file: {bgzip_filename}")
        logging.info(f"Output location: {output_location}")

        attribute_dict = {"vep.gff_location": output_location}
        self.dataflow({'attribute_dict': attribute_dict}, 2)
