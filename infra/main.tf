terraform { required_version = ">= 1.14.2" }
variable "python_exe" { type = string }
locals {
  machines = {
    "Ubuntu-LB-TseplyaevaM" = {
      "name"   = "Ubuntu-LB-TseplyaevaM",
      "ip"     = "192.168.204.86",
      "cpus"   = 2,
      "memory" = 1024,
      "disk"   = 20,
      "lab"    = "kt6"
    },
    "Ubuntu-App1-TseplyaevaM" = {
      "name"   = "Ubuntu-App1-TseplyaevaM",
      "ip"     = "192.168.204.87",
      "cpus"   = 1,
      "memory" = 768,
      "disk"   = 10,
      "lab"    = "kt6"
    },
    "Ubuntu-App2-TseplyaevaM" = {
      "name"   = "Ubuntu-App2-TseplyaevaM",
      "ip"     = "192.168.204.88",
      "cpus"   = 1,
      "memory" = 768,
      "disk"   = 10,
      "lab"    = "kt6"
    }
  }
}
resource "terraform_data" "vm" {
  for_each = local.machines
  input    = each.value
  provisioner "local-exec" {
    interpreter = ["PowerShell", "-NoProfile", "-NonInteractive", "-Command"]
    command     = "& $env:LAB_PYTHON $env:LAB_PROVISION; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"
    environment = {
      LAB_PYTHON    = var.python_exe
      LAB_PROVISION = "${path.module}/provision.py"
      LAB_VM_SPEC   = jsonencode(each.value)
      PYTHONUTF8    = "1"
    }
  }
}
output "machines" { value = local.machines }
