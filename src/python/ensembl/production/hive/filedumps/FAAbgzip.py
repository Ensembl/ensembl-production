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
Compresses a FASTA dump with bgzip and indexes it with samtools faidx.
"""

import logging
import subprocess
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


class FAAbgzip(eHive.BaseRunnable):
    def run(self):
        output_filename = Path(self.param_required("output_filename"))
        bgzip_filename = output_filename.with_name(output_filename.name + ".bgz")

        if not output_filename.is_file() or output_filename.stat().st_size == 0:
            # Empty dumps are legitimate (e.g. no ncRNA); there is nothing to index.
            logging.warning(f"Skipping empty or missing file: {output_filename}")
            self.dataflow({'output_filename': str(output_filename)}, 3)
            return

        with open(bgzip_filename, "wb") as bgz:
            subprocess.run(["bgzip", "-c", str(output_filename)], stdout=bgz, check=True)
        subprocess.run(["samtools", "faidx", str(bgzip_filename)], check=True)

        output_location = relative_location(bgzip_filename.parent, self.param("dump_dir"))

        logging.info(f"Original file: {output_filename}")
        logging.info(f"Compressed file: {bgzip_filename}")
        logging.info(f"Output location: {output_location}")

        attribute_dict = {"vep.faa_location": output_location}
        self.dataflow({'attribute_dict': attribute_dict, 'trigger_next_step': 1}, 2)
        self.dataflow({'output_filename': str(output_filename)}, 3)
