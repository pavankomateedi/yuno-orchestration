# Persistent storage for the SQLite database so it survives task restarts/redeploys.
# An access point pins ownership/permissions; the container mounts it at /data.

resource "aws_efs_file_system" "data" {
  creation_token = "${var.project}-data"
  encrypted      = true
  tags           = { Name = "${var.project}-data" }
}

resource "aws_efs_mount_target" "data" {
  count           = length(aws_subnet.public)
  file_system_id  = aws_efs_file_system.data.id
  subnet_id       = aws_subnet.public[count.index].id
  security_groups = [aws_security_group.efs.id]
}

resource "aws_efs_access_point" "data" {
  file_system_id = aws_efs_file_system.data.id
  posix_user {
    uid = 1000
    gid = 1000
  }
  root_directory {
    path = "/yuno"
    creation_info {
      owner_uid   = 1000
      owner_gid   = 1000
      permissions = "0755"
    }
  }
  tags = { Name = "${var.project}-data-ap" }
}
