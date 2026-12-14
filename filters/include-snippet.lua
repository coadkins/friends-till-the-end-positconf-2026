--- include-snippet.lua: fill a code block from a named region of a source file.
---
---   ```{.python include="examples/penguin_features/pipeline.py" snippet="name"}
---   import polars.selectors as cs
---   ```
---
--- Copies the lines strictly between `# start snippet name` and
--- `# end snippet name` (any indentation) so slide code can't drift from the
--- example it comes from. Text already in the block is kept as a preamble,
--- separated by a blank line. A missing file or marker fails the render rather
--- than silently putting the wrong code on a slide. Paths are relative to the
--- project root.

local function literal(s)
  return (s:gsub("%p", "%%%0"))
end

function CodeBlock(cb)
  local path, name = cb.attributes.include, cb.attributes.snippet
  if not path then
    return nil
  end
  if not name then
    error("include-snippet: " .. path .. " included without a snippet= name")
  end

  local fh = io.open(path)
  if not fh then
    error("include-snippet: cannot open " .. path)
  end
  local start_pat = "^%s*#%s*start snippet " .. literal(name) .. "%s*$"
  local end_pat = "^%s*#%s*end snippet " .. literal(name) .. "%s*$"
  local lines, inside, closed = {}, false, false
  for line in fh:lines() do
    if inside and line:match(end_pat) then
      closed = true
      break
    elseif inside then
      table.insert(lines, line)
    elseif line:match(start_pat) then
      inside = true
    end
  end
  fh:close()
  if not closed then
    error(string.format("include-snippet: snippet %q not found in %s", name, path))
  end

  local text = table.concat(lines, "\n")
  if cb.text ~= "" then
    text = cb.text .. "\n\n" .. text
  end
  cb.text = text
  cb.attributes.include = nil
  cb.attributes.snippet = nil
  return cb
end
