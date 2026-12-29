set -eu

chrome=google-chrome
if [ "$(uname)" = Darwin ]; then
  chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
fi

temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
HUGO_RELATIVEURLS=true hugo --destination "$temp/site" --quiet

print_cv() {
  "${CHROME:-$chrome}" --headless --disable-gpu --user-data-dir="$temp/profile" --no-pdf-header-footer \
    --print-to-pdf="$temp/gg-$1.pdf" "file://$temp/site/$2/index.html"
  test -s "$temp/gg-$1.pdf"
}

print_cv en cv
print_cv pt pt/cv
mkdir -p static/cv
mv "$temp"/gg-*.pdf static/cv/
