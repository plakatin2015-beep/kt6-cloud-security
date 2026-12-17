variable "ssh_private_key_file" { type = string }
variable "ssh_known_hosts_file" { type = string }
resource "terraform_data" "application" {
  depends_on = [terraform_data.vm]
  triggers_replace = concat(
    [for name in sort(keys(terraform_data.vm)) : terraform_data.vm[name].id],
    [for file in sort(tolist(fileset("${path.module}/../ansible", "**"))) : filesha256("${path.module}/../ansible/${file}") if !contains(["vault.yml", "files/lab-ca.crt"], file)],
    [for file in ["deploy.py", "bootstrap_control.py", "verify.py", "failover.py", "inspect.sh"] : filesha256("${path.module}/../${file}")]
  )
  provisioner "local-exec" {
    interpreter = ["PowerShell", "-NoProfile", "-NonInteractive", "-Command"]
    command     = "& $env:LAB_PYTHON $env:LAB_DEPLOY; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"
    environment = {
      LAB_PYTHON      = var.python_exe
      LAB_DEPLOY      = "${path.module}/../deploy.py"
      LAB_SSH_KEY     = var.ssh_private_key_file
      LAB_KNOWN_HOSTS = var.ssh_known_hosts_file
      PYTHONUTF8      = "1"
    }
  }
}

