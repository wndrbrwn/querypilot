data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewerExceptHostHeader"
}

# VPC 오리진: CloudFront 가 내부 ALB 에 AWS 내부망으로 접속한다.
# ALB 를 인터넷에 공개하지 않아도 되고, 엣지→ALB 구간이 공용 인터넷을 지나지 않는다.
resource "aws_cloudfront_vpc_origin" "alb" {
  vpc_origin_endpoint_config {
    name                   = "${var.project}-alb"
    arn                    = aws_lb.main.arn
    http_port              = 80
    https_port             = 443
    origin_protocol_policy = "http-only"

    origin_ssl_protocols {
      items    = ["TLSv1.2"]
      quantity = 1
    }
  }
}

resource "aws_cloudfront_distribution" "main" {
  enabled         = true
  comment         = var.project
  price_class     = "PriceClass_200" # 한국 엣지 포함, 남미·호주 제외
  is_ipv6_enabled = true
  http_version    = "http2and3"

  origin {
    origin_id   = "alb"
    domain_name = aws_lb.main.dns_name

    vpc_origin_config {
      vpc_origin_id = aws_cloudfront_vpc_origin.alb.id
      # 질문 API 는 LLM 호출·재시도로 길어질 수 있다. 60초가 계정 기본 최대
      origin_read_timeout = 60
    }
  }

  # API·SPA 모두 캐시하지 않고 쿠키·쿼리·헤더를 그대로 전달(인증 응답이 캐시되는 사고 방지)
  default_cache_behavior {
    target_origin_id         = "alb"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
    compress                 = true
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
    minimum_protocol_version       = "TLSv1.2_2021" # 기본 인증서에서는 무시되지만 의도를 남긴다
  }
}
