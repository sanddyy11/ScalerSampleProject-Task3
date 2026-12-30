variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "ap-south-1"
}
variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "devops-task-board"
}
variable "vpc_cidr" {
  description = "IP address range for the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "CIDR ranges for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}
variable "private_subnet_cidrs" {
  description = "CIDR ranges for private subnets"
  type        = list(string)
  default     = ["10.0.11.0/24", "10.0.12.0/24"]
}
variable "cluster_name" {
  description = "Name of the EKS cluster"
  type        = string
  default     = "devops-task-board-cluster"
}
variable "database_subnet_cidrs" {
  description = "CIDR ranges for private database subnets"
  type        = list(string)
  default     = ["10.0.21.0/24", "10.0.22.0/24"]
}

variable "worker_node_security_group_id" {
  description = "Security group attached to EKS worker nodes"
  type        = string
}
