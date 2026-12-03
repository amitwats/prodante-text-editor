; Tree-sitter highlight query for Terraform / HCL (grammar: tree-sitter-hcl).
;
; Capture names must match keys of Textual's TextAreaTheme syntax styles
; (e.g. @keyword, @string, @comment, @number, @function.call, ...).
; Later patterns take precedence over earlier ones for the same text.

(comment) @comment

; ---- Literals --------------------------------------------------------------
(numeric_lit) @number
(bool_lit) @boolean
(null_lit) @constant.builtin

(string_lit) @string
(quoted_template) @string
(heredoc_template) @string
(heredoc_identifier) @punctuation.special

(template_interpolation_start) @punctuation.special
(template_interpolation_end) @punctuation.special
(template_directive) @keyword

; ---- Blocks: `resource "aws_instance" "web" { ... }` ------------------------
(block (identifier) @keyword)
(block (string_lit (template_literal) @type))

; ---- Attributes and expressions --------------------------------------------
(attribute (identifier) @yaml.field)
(object_elem key: (expression (variable_expr (identifier) @yaml.field)))

(function_call (identifier) @function.call)

((variable_expr (identifier) @variable.builtin)
  (#any-of? @variable.builtin "var" "local" "module" "data" "path" "each" "count" "self" "terraform"))

((variable_expr (identifier) @type.builtin)
  (#any-of? @type.builtin "string" "number" "bool" "list" "map" "set" "object" "tuple" "any"))

(get_attr (identifier) @variable)

; ---- Keywords and punctuation ----------------------------------------------
["for" "in" "if"] @repeat

["=" "==" "!=" "<" ">" "<=" ">=" "&&" "||" "!" "+" "-" "*" "/" "%" "?" ":" "=>"] @operator

["{" "}" "[" "]" "(" ")"] @punctuation.bracket
["." ","] @punctuation.delimiter
(ellipsis) @punctuation.delimiter
