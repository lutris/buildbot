#!/bin/sh

# Checks that an unpacked runner can run in a runtime: every binary has to find
# its libraries. This runs inside the platform container of the runtime, which
# has what the players have; use tools/check-runner.sh to start it.

runner_dir=$1
shift

failed=0
for executable in "$@"; do
    if [ ! -x "${runner_dir}/${executable}" ]; then
        echo "Missing executable: ${executable}"
        failed=1
    fi
done

# File names may have spaces, and a pipe would lose the result of the loop
file_list=$(mktemp)
find "$runner_dir" -type f > "$file_list"
while IFS= read -r path; do
    if [ "$(head -c 4 "$path" | tail -c 3)" != "ELF" ]; then
        continue
    fi
    missing=$(ldd "$path" 2>/dev/null | grep "not found")
    if [ -n "$missing" ]; then
        echo "${path#"$runner_dir"/} is missing libraries:"
        echo "$missing"
        failed=1
    fi
done < "$file_list"
rm -f "$file_list"

if [ $failed -eq 0 ]; then
    echo "All binaries find their libraries"
fi
exit $failed
